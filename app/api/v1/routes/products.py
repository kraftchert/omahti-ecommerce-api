import uuid
from decimal import Decimal
from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.user import User
from app.schemas.product import ProductCreateRequest, ProductUpdateRequest, ProductResponse, ProductListResponse
from app.services.product_service import ProductService
from app.api.v1.deps import require_admin
from app.utils.pagination import PaginatedResponse

router = APIRouter(prefix="/products", tags=["Products"])


@router.get(
    "/",
    response_model=PaginatedResponse[ProductListResponse],
    summary="List products with search, filter, and pagination",
)
async def list_products(
    page: int = Query(default=1, ge=1, description="Page number"),
    limit: int = Query(default=20, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(default=None, max_length=100, description="Search by name or description"),
    category: Optional[str] = Query(default=None, description="Filter by category slug"),
    min_price: Optional[Decimal] = Query(default=None, ge=0, description="Minimum price"),
    max_price: Optional[Decimal] = Query(default=None, ge=0, description="Maximum price"),
    sort_by: str = Query(default="created_at", description="Sort field: created_at, price, name, stock"),
    order: str = Query(default="desc", pattern="^(asc|desc)$", description="Sort order: asc or desc"),
    db: AsyncSession = Depends(get_db),
):
    """
    List products with optional filtering and pagination.
    No authentication required — publicly accessible.
    """
    service = ProductService(db)
    products, total = await service.list_products(
        page=page, limit=limit, search=search, category_slug=category,
        min_price=min_price, max_price=max_price, sort_by=sort_by, order=order,
    )
    return PaginatedResponse.create(items=products, total=total, page=page, limit=limit)


@router.get("/{slug}", response_model=ProductResponse, summary="Get product by slug")
async def get_product(slug: str, db: AsyncSession = Depends(get_db)):
    """Get full details of a single product by its URL slug."""
    service = ProductService(db)
    return await service.get_by_slug(slug)


@router.post(
    "/",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    summary="[Admin] Create a new product",
)
async def create_product(
    data: ProductCreateRequest,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin only: create a new product listing."""
    service = ProductService(db)
    return await service.create(data)


@router.patch(
    "/{product_id}",
    response_model=ProductResponse,
    summary="[Admin] Update a product",
)
async def update_product(
    product_id: uuid.UUID,
    data: ProductUpdateRequest,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin only: update product details. Only provided fields are updated."""
    service = ProductService(db)
    return await service.update(product_id, data)


@router.delete(
    "/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="[Admin] Delete a product",
)
async def delete_product(
    product_id: uuid.UUID,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin only: permanently delete a product."""
    service = ProductService(db)
    await service.delete(product_id)
