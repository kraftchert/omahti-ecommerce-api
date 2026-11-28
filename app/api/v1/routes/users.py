import uuid
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import UserResponse, UserUpdateRequest, ChangePasswordRequest, AdminUpdateUserRequest
from app.schemas.auth import MessageResponse
from app.api.v1.deps import get_current_user, require_admin
from app.core.security import verify_password, hash_password
from app.utils.exceptions import BadRequestException, NotFoundException
from app.utils.pagination import PaginatedResponse

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse, summary="Get my profile")
async def get_my_profile(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return current_user


@router.patch("/me", response_model=UserResponse, summary="Update my profile")
async def update_my_profile(
    data: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update profile fields (full_name, phone, avatar_url). Only provided fields are updated."""
    if data.full_name is not None:
        current_user.full_name = data.full_name
    if data.phone is not None:
        current_user.phone = data.phone
    if data.avatar_url is not None:
        current_user.avatar_url = data.avatar_url
    await db.flush()
    await db.refresh(current_user)
    return current_user


@router.patch("/me/password", response_model=MessageResponse, summary="Change my password")
async def change_password(
    data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Change the authenticated user's password. Requires the current password for verification."""
    if not verify_password(data.current_password, current_user.hashed_password):
        raise BadRequestException("Current password is incorrect")
    current_user.hashed_password = hash_password(data.new_password)
    return MessageResponse(message="Password changed successfully")


# ── Admin endpoints ───────────────────────────────────────────────────────────

@router.get(
    "/",
    response_model=PaginatedResponse[UserResponse],
    summary="[Admin] List all users",
)
async def list_users(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin only: list all users with pagination."""
    offset = (page - 1) * limit
    users_result = await db.execute(select(User).offset(offset).limit(limit).order_by(User.created_at.desc()))
    users = list(users_result.scalars().all())
    total_result = await db.execute(select(func.count(User.id)))
    total = total_result.scalar_one()
    return PaginatedResponse.create(items=users, total=total, page=page, limit=limit)


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="[Admin] Get user by ID",
)
async def get_user(
    user_id: uuid.UUID,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin only: get details of any user by their UUID."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise NotFoundException("User not found")
    return user


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    summary="[Admin] Update user role or status",
)
async def admin_update_user(
    user_id: uuid.UUID,
    data: AdminUpdateUserRequest,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin only: update a user's role or active status."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise NotFoundException("User not found")
    if data.role is not None:
        user.role = data.role
    if data.is_active is not None:
        user.is_active = data.is_active
    await db.flush()
    await db.refresh(user)
    return user


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="[Admin] Delete a user",
)
async def delete_user(
    user_id: uuid.UUID,
    current_admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin only: permanently delete a user account."""
    if user_id == current_admin.id:
        raise BadRequestException("You cannot delete your own admin account")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise NotFoundException("User not found")
    await db.delete(user)
