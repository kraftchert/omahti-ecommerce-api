import uuid
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.user import User
from app.schemas.cart import AddToCartRequest, UpdateCartItemRequest, CartResponse
from app.services.cart_service import CartService
from app.api.v1.deps import get_current_user

router = APIRouter(prefix="/cart", tags=["Cart"])


@router.get("/", response_model=CartResponse, summary="View my cart")
async def get_cart(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the authenticated user's current cart with all items and total."""
    service = CartService(db)
    cart = await service.get_or_create_cart(current_user.id)
    return cart


@router.post(
    "/items",
    response_model=CartResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add item to cart",
)
async def add_to_cart(
    data: AddToCartRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add a product to the cart. If it already exists, the quantity is incremented."""
    service = CartService(db)
    cart = await service.add_item(current_user.id, data.product_id, data.quantity)
    return cart


@router.patch(
    "/items/{item_id}",
    response_model=CartResponse,
    summary="Update cart item quantity",
)
async def update_cart_item(
    item_id: uuid.UUID,
    data: UpdateCartItemRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update the quantity of a specific item in the cart."""
    service = CartService(db)
    cart = await service.update_item(current_user.id, item_id, data.quantity)
    return cart


@router.delete(
    "/items/{item_id}",
    response_model=CartResponse,
    summary="Remove item from cart",
)
async def remove_cart_item(
    item_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Remove a specific item from the cart."""
    service = CartService(db)
    cart = await service.remove_item(current_user.id, item_id)
    return cart


@router.delete("/", status_code=status.HTTP_204_NO_CONTENT, summary="Clear my cart")
async def clear_cart(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Remove all items from the authenticated user's cart."""
    service = CartService(db)
    await service.clear_cart(current_user.id)
