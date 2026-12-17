"""Authentication service for registration, login, password hashing, and JWT."""

from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from passlib.context import CryptContext

from src.core.config import Settings
from src.db.postgres import PostgresClient
from src.models.schemas import LoginRequest, RegisterRequest, TokenResponse, UserProfile

security_scheme = HTTPBearer()
pwd_context = CryptContext(schemes=["pbkdf2_sha256", "bcrypt"], deprecated="auto")


class AuthService:
    """Handles user registration, authentication, and JWT lifecycle."""

    def __init__(self, settings: Settings, postgres: PostgresClient) -> None:
        self.settings = settings
        self.postgres = postgres

    def hash_password(self, password: str) -> str:
        """Hash a plaintext password."""
        return pwd_context.hash(password)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a plaintext password against a stored hash."""
        return pwd_context.verify(plain_password, hashed_password)

    def create_access_token(self, user_id: str, email: str) -> str:
        """Generate a signed JWT access token."""
        now = datetime.now(timezone.utc)
        expire = now + timedelta(minutes=self.settings.JWT_EXPIRE_MINUTES)
        payload = {
            "sub": user_id,
            "email": email,
            "iat": int(now.timestamp()),
            "exp": int(expire.timestamp()),
        }
        return jwt.encode(
            payload,
            self.settings.JWT_SECRET_KEY,
            algorithm=self.settings.JWT_ALGORITHM,
        )

    def decode_token(self, token: str) -> dict:
        """Decode and validate a JWT access token."""
        try:
            return jwt.decode(
                token,
                self.settings.JWT_SECRET_KEY,
                algorithms=[self.settings.JWT_ALGORITHM],
            )
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc

    async def register(self, payload: RegisterRequest) -> UserProfile:
        """Register a new user account."""
        existing = await self.postgres.get_user_by_email(payload.email)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        hashed = self.hash_password(payload.password)
        user = await self.postgres.create_user(
            email=payload.email,
            hashed_password=hashed,
            full_name=payload.full_name,
        )
        return UserProfile(
            user_id=user["user_id"],
            email=user["email"],
            full_name=user["full_name"],
        )

    async def login(self, payload: LoginRequest) -> TokenResponse:
        """Authenticate user credentials and return a JWT token."""
        user = await self.postgres.get_user_by_email(payload.email)
        if user is None or not self.verify_password(payload.password, user["hashed_password"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = self.create_access_token(user_id=user["user_id"], email=user["email"])
        return TokenResponse(access_token=token)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
) -> UserProfile:
    """FastAPI dependency to extract and validate the current authenticated user."""
    auth_service: AuthService = request.app.state.auth_service
    claims = auth_service.decode_token(credentials.credentials)
    email = claims.get("email")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing user claims.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = await auth_service.postgres.get_user_by_email(email)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return UserProfile(
        user_id=user["user_id"],
        email=user["email"],
        full_name=user["full_name"],
    )
