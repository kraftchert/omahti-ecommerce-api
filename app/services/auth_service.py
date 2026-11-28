import uuid
import secrets
from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.user import User, UserRole
from app.core.security import hash_password, verify_password, create_access_token, create_refresh_token, decode_token
from app.core.email import send_verification_email, send_password_reset_email, EmailResult
from app.schemas.auth import RegisterRequest, LoginRequest
from app.utils.exceptions import BadRequestException, UnauthorizedException, ConflictException
from jose import JWTError


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def register(self, data: RegisterRequest) -> tuple[User, EmailResult]:
        """
        Register a new user and trigger a verification email.
        Returns (user, email_result) — email_result carries the debug_token
        when Resend is not configured.
        """
        # Check email uniqueness
        result = await self.db.execute(select(User).where(User.email == data.email))
        if result.scalar_one_or_none():
            raise ConflictException("An account with this email already exists")

        verification_token = secrets.token_urlsafe(32)
        user = User(
            email=data.email,
            hashed_password=hash_password(data.password),
            full_name=data.full_name,
            phone=data.phone,
            role=UserRole.USER,
            is_active=True,
            is_verified=False,
            verification_token=verification_token,
        )
        self.db.add(user)
        await self.db.flush()

        email_result = await send_verification_email(user.email, user.full_name, verification_token)
        return user, email_result

    async def login(self, data: LoginRequest) -> tuple[str, str]:
        """Authenticate user. Returns (access_token, refresh_token)."""
        result = await self.db.execute(select(User).where(User.email == data.email))
        user = result.scalar_one_or_none()

        if not user or not verify_password(data.password, user.hashed_password):
            raise UnauthorizedException("Invalid email or password")
        if not user.is_active:
            raise UnauthorizedException("Your account has been deactivated")

        access_token = create_access_token(
            subject=str(user.id),
            extra_claims={"role": user.role.value, "email": user.email},
        )
        refresh_token = create_refresh_token(subject=str(user.id))
        return access_token, refresh_token

    async def refresh(self, refresh_token: str) -> tuple[str, str]:
        """Issue a new token pair from a valid refresh token."""
        try:
            payload = decode_token(refresh_token)
            if payload.get("type") != "refresh":
                raise UnauthorizedException("Invalid token type")
            user_id = payload.get("sub")
        except JWTError:
            raise UnauthorizedException("Invalid or expired refresh token")

        result = await self.db.execute(select(User).where(User.id == uuid.UUID(user_id)))
        user = result.scalar_one_or_none()
        if not user or not user.is_active:
            raise UnauthorizedException("User not found or deactivated")

        access_token = create_access_token(
            subject=str(user.id),
            extra_claims={"role": user.role.value, "email": user.email},
        )
        new_refresh = create_refresh_token(subject=str(user.id))
        return access_token, new_refresh

    async def verify_email(self, token: str) -> None:
        """Mark user as verified if token matches."""
        result = await self.db.execute(
            select(User).where(User.verification_token == token)
        )
        user = result.scalar_one_or_none()
        if not user:
            raise BadRequestException("Invalid or expired verification token")
        if user.is_verified:
            raise BadRequestException("Email is already verified")

        user.is_verified = True
        user.verification_token = None

    async def forgot_password(self, email: str) -> EmailResult:
        """
        Generate reset token and send password reset email.
        Returns EmailResult — carries debug_token when Resend is not configured.
        Always returns success even if email is not registered (security best practice).
        """
        result = await self.db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if not user:
            # Don't reveal whether the email is registered
            from app.core.email import EmailResult
            return EmailResult(sent=False)

        reset_token = secrets.token_urlsafe(32)
        user.reset_token = reset_token
        user.reset_token_expires = datetime.now(timezone.utc) + timedelta(hours=1)

        email_result = await send_password_reset_email(user.email, user.full_name, reset_token)
        return email_result

    async def reset_password(self, token: str, new_password: str) -> None:
        """Reset password using a valid, non-expired reset token."""
        result = await self.db.execute(
            select(User).where(User.reset_token == token)
        )
        user = result.scalar_one_or_none()
        if not user or not user.reset_token_expires:
            raise BadRequestException("Invalid or expired reset token")
        expires = user.reset_token_expires
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires < datetime.now(timezone.utc):
            raise BadRequestException("Reset token has expired. Please request a new one")

        user.hashed_password = hash_password(new_password)
        user.reset_token = None
        user.reset_token_expires = None
