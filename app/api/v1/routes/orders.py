from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.user import User
from app.models.order import OrderStatus
from app.schemas.order import (
    CheckoutRequest, PayOrderRequest, OrderResponse,
    OrderSummaryResponse, PaymentResponse, UpdateOrderStatusRequest, AdminOrderResponse,
)
from app.services.order_service import OrderService
from app.api.v1.deps import get_current_user, require_admin
from app.utils.pagination import PaginatedResponse

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post(
    "/checkout",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Checkout — create order from cart",
)
async def checkout(
    data: CheckoutRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Create an order from all items in the user's cart.
    Stock is deducted immediately. Cart is cleared on success.
    """
    service = OrderService(db)
    order = await service.checkout(current_user.id, data)
    return order


@router.post(
    "/{order_number}/pay",
    response_model=PaymentResponse,
    summary="Pay for an order (payment gateway simulation)",
)
async def pay_order(
    order_number: str,
    data: PayOrderRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Simulate a payment gateway call. Always succeeds.

    - Validates the order belongs to the authenticated user.
    - Only `pending` orders can be paid.
    - On success: status → `confirmed`, `payment_method` and `paid_at` are recorded.

    **Supported payment methods:** `credit_card`, `bank_transfer`, `e_wallet`
    """
    service = OrderService(db)
    order = await service.pay_order(current_user.id, order_number, data)
    return PaymentResponse(
        order_number=order.order_number,
        status=order.status,
        payment_method=order.payment_method,
        paid_at=order.paid_at,
        message="Payment successful. Your order has been confirmed!",
    )


@router.get(
    "/",
    response_model=PaginatedResponse[OrderSummaryResponse],
    summary="List my orders",
)
async def list_my_orders(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all orders placed by the authenticated user, paginated, newest first."""
    service = OrderService(db)
    orders, total = await service.get_user_orders(current_user.id, page, limit)
    return PaginatedResponse.create(items=orders, total=total, page=page, limit=limit)


@router.get(
    "/admin/all",
    response_model=PaginatedResponse[AdminOrderResponse],
    summary="[Admin] List all orders",
)
async def admin_list_orders(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    status_filter: Optional[OrderStatus] = Query(default=None, alias="status"),
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin only: list all orders across all users, with optional status filter."""
    service = OrderService(db)
    orders, total = await service.admin_get_all_orders(page, limit, status_filter)
    return PaginatedResponse.create(items=orders, total=total, page=page, limit=limit)


@router.get(
    "/{order_number}",
    response_model=OrderResponse,
    summary="Get order detail",
)
async def get_order_detail(
    order_number: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get full details of a specific order. Only the order owner can access it."""
    service = OrderService(db)
    return await service.get_order_detail(current_user.id, order_number)


@router.post(
    "/{order_number}/cancel",
    response_model=OrderResponse,
    summary="Cancel an order",
)
async def cancel_order(
    order_number: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Cancel a pending order. Stock is restored. Only pending orders can be cancelled."""
    service = OrderService(db)
    return await service.cancel_order(current_user.id, order_number)


@router.patch(
    "/admin/{order_number}/status",
    response_model=AdminOrderResponse,
    summary="[Admin] Update order status",
)
async def admin_update_order_status(
    order_number: str,
    data: UpdateOrderStatusRequest,
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Admin only: manually update an order's status."""
    service = OrderService(db)
    return await service.admin_update_status(order_number, data.status)
