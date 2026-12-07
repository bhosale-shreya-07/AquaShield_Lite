"""Authentication endpoints for user registration, login, session verification, and logout."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import User
from app.schemas import UserLoginIn, UserRegisterIn
from app.services.auth_service import AuthService, get_current_user
from app.utils.helpers import build_response

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegisterIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Register a new dashboard account and issue a Bearer access token."""
    result = AuthService(settings).register_user(db=db, payload=payload)
    return build_response(
        success=True,
        message="Account registered successfully",
        data=result,
    )


@router.post("/login")
def login(
    payload: UserLoginIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Authenticate user credentials and issue a Bearer access token."""
    result = AuthService(settings).authenticate_user(db=db, payload=payload)
    return build_response(
        success=True,
        message="Login successful",
        data=result,
    )


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)) -> dict:
    """Return the currently authenticated user's profile."""
    return build_response(
        success=True,
        message="Authenticated user retrieved successfully",
        data=AuthService.serialize_user(current_user),
    )


@router.post("/logout")
def logout(current_user: User = Depends(get_current_user)) -> dict:
    """Acknowledge client logout for an authenticated session."""
    return build_response(
        success=True,
        message="Logged out successfully",
        data={"email": current_user.email},
    )
