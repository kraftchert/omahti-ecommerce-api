from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.db.session import get_db
from app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    RefreshTokenRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    TokenResponse,
    MessageResponse,
)
from app.schemas.user import UserResponse
from app.services.auth_service import AuthService
from app.api.v1.deps import get_current_user
from app.models.user import User

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register(data: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """
    Register a new user. A verification email is sent via Resend (or logged in dev mode).
    Password requirements: min 8 chars, uppercase, lowercase, digit, special char.
    """
    service = AuthService(db)
    _, email_result = await service.register(data)
    debug_token = email_result.debug_token if (settings.DEBUG and not email_result.sent) else None
    return MessageResponse(
        message="Registration successful! Please check your email to verify your account.",
        debug_token=debug_token,
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login and obtain JWT tokens",
)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    """
    Authenticate with email and password.
    Returns a short-lived access token (15 min) and a long-lived refresh token (7 days).
    """
    service = AuthService(db)
    access_token, refresh_token = await service.login(data)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Logout current session",
)
async def logout(_: User = Depends(get_current_user)):
    """Acknowledge logout. Clients should discard stored access and refresh tokens."""
    return MessageResponse(message="Logged out successfully")


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
)
async def refresh_token(data: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
    """Use a valid refresh token to obtain a new access token + refresh token pair."""
    service = AuthService(db)
    access_token, new_refresh = await service.refresh(data.refresh_token)
    return TokenResponse(access_token=access_token, refresh_token=new_refresh)


@router.get(
    "/verify-email",
    response_model=MessageResponse,
    summary="Verify email address via token",
)
async def verify_email(token: str = Query(...), db: AsyncSession = Depends(get_db)):
    """Verify a user's email address using the token sent in the registration email."""
    service = AuthService(db)
    await service.verify_email(token)
    return MessageResponse(message="Email verified successfully! You can now log in.")


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    summary="Request a password reset email",
)
async def forgot_password(data: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    """
    Send a password reset link to the provided email.
    For security, always returns success even if the email is not registered.
    """
    service = AuthService(db)
    email_result = await service.forgot_password(data.email)
    debug_token = email_result.debug_token if (settings.DEBUG and not email_result.sent) else None
    return MessageResponse(
        message="If that email is registered, a password reset link has been sent.",
        debug_token=debug_token,
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Reset password using reset token",
)
async def reset_password(data: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    """Reset password using the token received in the password reset email."""
    service = AuthService(db)
    await service.reset_password(data.token, data.new_password)
    return MessageResponse(message="Password reset successfully! Please log in with your new password.")


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get currently authenticated user profile",
)
async def get_me(current_user: User = Depends(get_current_user)):
    """Return the profile of the currently authenticated user."""
    return current_user
