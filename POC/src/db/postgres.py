"""PostgreSQL client for users, sessions, chat history, and timing logs."""

from typing import Any
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from src.core.config import Settings
from src.core.timing import StepTimings


class PostgresClient:
    """Manages PostgreSQL connection pool and persistence operations."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._pool: AsyncConnectionPool | None = None

    def _conninfo(self) -> str:
        return (
            f"host={self.settings.POSTGRES_HOST} "
            f"port={self.settings.POSTGRES_PORT} "
            f"dbname={self.settings.POSTGRES_DB} "
            f"user={self.settings.POSTGRES_USER} "
            f"password={self.settings.POSTGRES_PASSWORD}"
        )

    async def connect(self) -> None:
        """Initialize the PostgreSQL connection pool and ensure tables exist."""
        self._pool = AsyncConnectionPool(
            conninfo=self._conninfo(),
            min_size=1,
            max_size=10,
            open=False,
            kwargs={"row_factory": dict_row},
        )
        await self._pool.open()
        await self._ensure_tables()

    async def _ensure_tables(self) -> None:
        """Create required tables if they do not exist."""
        if self._pool is None:
            raise RuntimeError("Postgres pool is not connected.")

        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                        email TEXT UNIQUE NOT NULL,
                        hashed_password TEXT NOT NULL,
                        full_name TEXT NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
                await cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS chat_turns (
                        id BIGSERIAL PRIMARY KEY,
                        session_id TEXT NOT NULL,
                        user_id TEXT NOT NULL,
                        role TEXT NOT NULL,
                        content TEXT NOT NULL,
                        timings JSONB,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
                await cur.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_chat_turns_session_created
                    ON chat_turns (session_id, created_at);
                    """
                )
            await conn.commit()

    async def disconnect(self) -> None:
        """Close the PostgreSQL connection pool."""
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def create_user(self, email: str, hashed_password: str, full_name: str) -> dict[str, Any]:
        """Persist a new user record."""
        if self._pool is None:
            raise RuntimeError("Postgres pool is not connected.")

        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO users (email, hashed_password, full_name)
                    VALUES (%s, %s, %s)
                    RETURNING user_id::text, email, full_name, created_at;
                    """,
                    (email, hashed_password, full_name),
                )
                row = await cur.fetchone()
            await conn.commit()
        return dict(row) if row else {}

    async def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        """Fetch a user record by email."""
        if self._pool is None:
            raise RuntimeError("Postgres pool is not connected.")

        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT user_id::text, email, hashed_password, full_name, created_at
                    FROM users
                    WHERE email = %s;
                    """,
                    (email,),
                )
                row = await cur.fetchone()
        return dict(row) if row else None

    async def save_chat_turn(
        self,
        session_id: str,
        user_id: str,
        role: str,
        content: str,
        timings: StepTimings | None = None,
    ) -> None:
        """Persist a multi-turn chat message and optional step timings."""
        if self._pool is None:
            raise RuntimeError("Postgres pool is not connected.")

        timings_json = Jsonb(timings.model_dump()) if timings is not None else None
        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO chat_turns (session_id, user_id, role, content, timings)
                    VALUES (%s, %s, %s, %s, %s);
                    """,
                    (session_id, user_id, role, content, timings_json),
                )
            await conn.commit()

    async def get_chat_history(self, session_id: str, limit: int = 10) -> list[dict[str, Any]]:
        """Retrieve recent conversation turns for multi-turn context in chronological order."""
        if self._pool is None:
            raise RuntimeError("Postgres pool is not connected.")

        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT role, content, timings, created_at
                    FROM chat_turns
                    WHERE session_id = %s
                    ORDER BY created_at DESC, id DESC
                    LIMIT %s;
                    """,
                    (session_id, limit),
                )
                rows = await cur.fetchall()
        return [dict(r) for r in reversed(rows)]

    async def get_user_sessions(self, user_id: str, limit: int = 30) -> list[dict[str, Any]]:
        """List distinct chat sessions for a user, ordered by most recent activity."""
        if self._pool is None:
            raise RuntimeError("Postgres pool is not connected.")

        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT
                        session_id,
                        COALESCE(
                            (
                                SELECT content
                                FROM chat_turns ct2
                                WHERE ct2.session_id = ct1.session_id
                                  AND ct2.user_id = ct1.user_id
                                  AND ct2.role = 'user'
                                ORDER BY ct2.created_at ASC, ct2.id ASC
                                LIMIT 1
                            ),
                            'New Chat'
                        ) AS title,
                        MAX(created_at) AS last_message_at,
                        COUNT(*) AS message_count
                    FROM chat_turns ct1
                    WHERE user_id = %s
                    GROUP BY session_id, user_id
                    ORDER BY MAX(created_at) DESC
                    LIMIT %s;
                    """,
                    (user_id, limit),
                )
                rows = await cur.fetchall()
        return [dict(r) for r in rows]


if __name__ == "__main__":
    import asyncio
    import sys
    from src.core.config import get_settings

    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    async def _test() -> None:
        settings = get_settings()
        # Override POSTGRES_HOST=localhost in .env if running outside Docker
        pg = PostgresClient(settings)
        await pg.connect()
        print("Postgres connected and tables verified.")
        await pg.save_chat_turn("test-session", "test-user", "user", "Hello!")
        history = await pg.get_chat_history("test-session", limit=5)
        print(f"Fetched {len(history)} turn(s):", history)
        await pg.disconnect()

    asyncio.run(_test())
