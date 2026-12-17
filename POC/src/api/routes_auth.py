"""Authentication API endpoints (register, login, profile)."""

from fastapi import APIRouter, Depends, Request, status
from src.auth.service import AuthService, get_current_user
from src.models.schemas import LoginRequest, RegisterRequest, TokenResponse, UserProfile

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _get_auth_service(request: Request) -> AuthService:
    return request.app.state.auth_service


@router.post("/register", response_model=UserProfile, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, request: Request) -> UserProfile:
    """Register a new user."""
    auth_service = _get_auth_service(request)
    return await auth_service.register(payload)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, request: Request) -> TokenResponse:
    """Authenticate user and issue JWT token."""
    auth_service = _get_auth_service(request)
    return await auth_service.login(payload)


@router.get("/me", response_model=UserProfile)
async def get_me(current_user: UserProfile = Depends(get_current_user)) -> UserProfile:
    """Return the authenticated user's profile."""
    return current_user
