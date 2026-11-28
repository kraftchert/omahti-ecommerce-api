import uuid
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.session import get_db
from app.models.category import Category
from app.models.user import User
from app.schemas.category import CategoryCreateRequest, CategoryUpdateRequest, CategoryResponse
from app.api.v1.deps import require_admin
from app.utils.exceptions import NotFoundException, ConflictException
from app.utils.slug import slugify

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get("/", response_model=list[CategoryResponse], summary="List all active categories")
async def list_categories(db: AsyncSession = Depends(get_db)):
    """Return all active categories. No authentication required."""
    result = await db.execute(
        select(Category).where(Category.is_active == True).order_by(Category.name)
    )
    return list(result.scalars().all())


@router.get("/{slug}", response_model=CategoryResponse, summary="Get category by slug")
async def get_category(slug: str, db: AsyncSession = Depends(get_db)):
    """Get a single category by its slug. No authentication required."""
    result = await db.execute(select(Category).where(Category.slug == slug))
    category = result.scalar_one_or_none()
    if not category:
        raise NotFoundException(f"Category '{slug}' not found")
    return category


@router.post(
    "/",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="[Admin] Create a new category",
)
async def create_category(
    data: CategoryCreateRequest,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin only: create a new product category."""
    slug = slugify(data.name)
    # Check slug uniqueness
    existing = await db.execute(select(Category).where(Category.slug == slug))
    if existing.scalar_one_or_none():
        raise ConflictException(f"Category with name '{data.name}' already exists")

    category = Category(
        name=data.name,
        slug=slug,
        description=data.description,
        image_url=data.image_url,
    )
    db.add(category)
    await db.flush()
    await db.refresh(category)
    return category


@router.patch(
    "/{category_id}",
    response_model=CategoryResponse,
    summary="[Admin] Update a category",
)
async def update_category(
    category_id: uuid.UUID,
    data: CategoryUpdateRequest,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin only: update category details."""
    result = await db.execute(select(Category).where(Category.id == category_id))
    category = result.scalar_one_or_none()
    if not category:
        raise NotFoundException("Category not found")

    if data.name is not None:
        new_slug = slugify(data.name)
        # Check slug uniqueness (excluding self)
        existing = await db.execute(
            select(Category).where(Category.slug == new_slug, Category.id != category_id)
        )
        if existing.scalar_one_or_none():
            raise ConflictException(f"Category with name '{data.name}' already exists")
        category.name = data.name
        category.slug = new_slug
    if data.description is not None:
        category.description = data.description
    if data.image_url is not None:
        category.image_url = data.image_url
    if data.is_active is not None:
        category.is_active = data.is_active

    await db.flush()
    await db.refresh(category)
    return category


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="[Admin] Delete a category",
)
async def delete_category(
    category_id: uuid.UUID,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin only: delete a category. Fails if products are still assigned."""
    result = await db.execute(select(Category).where(Category.id == category_id))
    category = result.scalar_one_or_none()
    if not category:
        raise NotFoundException("Category not found")
    await db.delete(category)
