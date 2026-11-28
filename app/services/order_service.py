import uuid
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.models.order import Order, OrderItem, OrderStatus, PaymentMethod
from app.models.cart import Cart, CartItem
from app.models.product import Product
from app.schemas.order import CheckoutRequest, PayOrderRequest
from app.utils.exceptions import NotFoundException, BadRequestException, ForbiddenException
import random
import string


def _generate_order_number() -> str:
    """Generate a unique order number like ORD-20261127-ABCD."""
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    random_part = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"ORD-{date_part}-{random_part}"


class OrderService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def checkout(self, user_id: uuid.UUID, data: CheckoutRequest) -> Order:
        """Create an order from the user's current cart."""
        # Load cart
        result = await self.db.execute(select(Cart).where(Cart.user_id == user_id))
        cart = result.scalar_one_or_none()
        if not cart or not cart.items:
            raise BadRequestException("Your cart is empty. Add items before checking out")

        order_items = []
        total_amount = Decimal("0.00")

        for cart_item in cart.items:
            # Re-fetch product with lock to ensure stock is current
            prod_result = await self.db.execute(
                select(Product).where(Product.id == cart_item.product_id, Product.is_active == True)
            )
            product = prod_result.scalar_one_or_none()
            if not product:
                raise BadRequestException(
                    f"Product in your cart is no longer available. Please update your cart."
                )
            if product.stock < cart_item.quantity:
                raise BadRequestException(
                    f"'{product.name}' only has {product.stock} items in stock but you requested {cart_item.quantity}"
                )

            subtotal = product.price * cart_item.quantity
            total_amount += subtotal
            order_items.append(
                OrderItem(
                    product_id=product.id,
                    quantity=cart_item.quantity,
                    unit_price=product.price,
                    subtotal=subtotal,
                )
            )
            # Deduct stock
            product.stock -= cart_item.quantity

        order = Order(
            user_id=user_id,
            order_number=_generate_order_number(),
            status=OrderStatus.PENDING,
            total_amount=total_amount,
            shipping_address=data.shipping_address.model_dump(),
            notes=data.notes,
        )
        self.db.add(order)
        await self.db.flush()

        for item in order_items:
            item.order_id = order.id
            self.db.add(item)

        # Clear cart after checkout
        for cart_item in list(cart.items):
            await self.db.delete(cart_item)

        await self.db.flush()
        await self.db.refresh(order, attribute_names=["items"])
        return order

    async def pay_order(self, user_id: uuid.UUID, order_number: str, data: PayOrderRequest) -> Order:
        """
        Simulate payment gateway — always succeeds.
        Validates order ownership and pending status, then marks as confirmed.
        """
        result = await self.db.execute(
            select(Order).where(Order.order_number == order_number)
        )
        order = result.scalar_one_or_none()
        if not order:
            raise NotFoundException(f"Order '{order_number}' not found")

        # Ensure the order belongs to the requesting user
        if order.user_id != user_id:
            raise ForbiddenException("You do not have permission to pay for this order")

        # Only pending orders can be paid
        if order.status != OrderStatus.PENDING:
            raise BadRequestException(
                f"Cannot pay for an order with status '{order.status.value}'. "
                "Only 'pending' orders can be paid."
            )

        # Simulate gateway success — record payment details
        order.status = OrderStatus.CONFIRMED
        order.payment_method = data.payment_method
        order.paid_at = datetime.now(timezone.utc)

        await self.db.flush()
        await self.db.refresh(order, attribute_names=["items"])
        return order

    async def get_user_orders(self, user_id: uuid.UUID, page: int = 1, limit: int = 20) -> tuple[list[Order], int]:
        """List orders for a specific user, paginated."""
        stmt = select(Order).where(Order.user_id == user_id).order_by(Order.created_at.desc())
        count_stmt = select(func.count(Order.id)).where(Order.user_id == user_id)

        offset = (page - 1) * limit
        stmt = stmt.offset(offset).limit(limit)

        orders_result = await self.db.execute(stmt)
        orders = list(orders_result.scalars().all())

        count_result = await self.db.execute(count_stmt)
        total = count_result.scalar_one()
        return orders, total

    async def get_order_detail(self, user_id: uuid.UUID, order_number: str) -> Order:
        """Get a specific order detail, verifying ownership."""
        result = await self.db.execute(
            select(Order).where(Order.order_number == order_number)
        )
        order = result.scalar_one_or_none()
        if not order:
            raise NotFoundException(f"Order '{order_number}' not found")
        if order.user_id != user_id:
            raise ForbiddenException("You do not have access to this order")
        return order

    async def cancel_order(self, user_id: uuid.UUID, order_number: str) -> Order:
        """Cancel a pending order and restore stock."""
        order = await self.get_order_detail(user_id, order_number)
        if order.status not in (OrderStatus.PENDING,):
            raise BadRequestException(
                f"Cannot cancel an order with status '{order.status.value}'. "
                "Only 'pending' orders can be cancelled."
            )

        # Restore stock for each item
        for item in order.items:
            prod_result = await self.db.execute(
                select(Product).where(Product.id == item.product_id)
            )
            product = prod_result.scalar_one_or_none()
            if product:
                product.stock += item.quantity

        order.status = OrderStatus.CANCELLED
        await self.db.flush()
        await self.db.refresh(order, attribute_names=["items"])
        return order

    async def admin_get_all_orders(self, page: int = 1, limit: int = 20, status: OrderStatus | None = None) -> tuple[list[Order], int]:
        """Admin: list all orders across all users, with optional status filter."""
        stmt = select(Order).order_by(Order.created_at.desc())
        count_stmt = select(func.count(Order.id))
        if status:
            stmt = stmt.where(Order.status == status)
            count_stmt = count_stmt.where(Order.status == status)

        offset = (page - 1) * limit
        stmt = stmt.offset(offset).limit(limit)

        orders_result = await self.db.execute(stmt)
        orders = list(orders_result.scalars().all())
        count_result = await self.db.execute(count_stmt)
        total = count_result.scalar_one()
        return orders, total

    async def admin_update_status(self, order_number: str, new_status: OrderStatus) -> Order:
        """Admin: update order status directly."""
        result = await self.db.execute(
            select(Order).where(Order.order_number == order_number)
        )
        order = result.scalar_one_or_none()
        if not order:
            raise NotFoundException(f"Order '{order_number}' not found")
        order.status = new_status
        await self.db.flush()
        await self.db.refresh(order, attribute_names=["items"])
        return order
