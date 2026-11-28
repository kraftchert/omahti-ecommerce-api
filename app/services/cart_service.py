import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.models.cart import Cart, CartItem
from app.models.product import Product
from app.utils.exceptions import NotFoundException, BadRequestException


class CartService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _load_cart(self, cart_id: uuid.UUID) -> Cart:
        """Reload cart with fresh items and products."""
        result = await self.db.execute(
            select(Cart)
            .where(Cart.id == cart_id)
            .options(selectinload(Cart.items).joinedload(CartItem.product))
            .execution_options(populate_existing=True)
        )
        return result.scalar_one()

    async def get_or_create_cart(self, user_id: uuid.UUID) -> Cart:
        """Get user's cart, creating one if it doesn't exist."""
        result = await self.db.execute(
            select(Cart)
            .where(Cart.user_id == user_id)
            .options(selectinload(Cart.items).joinedload(CartItem.product))
        )
        cart = result.scalar_one_or_none()
        if not cart:
            cart = Cart(user_id=user_id)
            self.db.add(cart)
            await self.db.flush()
            return await self._load_cart(cart.id)
        return cart

    async def add_item(self, user_id: uuid.UUID, product_id: uuid.UUID, quantity: int) -> Cart:
        """Add a product to cart, or update quantity if already present."""
        result = await self.db.execute(
            select(Product).where(Product.id == product_id, Product.is_active == True)
        )
        product = result.scalar_one_or_none()
        if not product:
            raise NotFoundException("Product not found or unavailable")
        if product.stock < quantity:
            raise BadRequestException(
                f"Insufficient stock. Available: {product.stock}, Requested: {quantity}"
            )

        cart = await self.get_or_create_cart(user_id)

        item_result = await self.db.execute(
            select(CartItem).where(
                CartItem.cart_id == cart.id, CartItem.product_id == product_id
            )
        )
        existing_item = item_result.scalar_one_or_none()

        if existing_item:
            new_qty = existing_item.quantity + quantity
            if product.stock < new_qty:
                raise BadRequestException(
                    f"Insufficient stock for total quantity {new_qty}. Available: {product.stock}"
                )
            existing_item.quantity = new_qty
        else:
            new_item = CartItem(cart_id=cart.id, product_id=product_id, quantity=quantity)
            self.db.add(new_item)

        await self.db.flush()
        return await self._load_cart(cart.id)

    async def update_item(self, user_id: uuid.UUID, item_id: uuid.UUID, quantity: int) -> Cart:
        """Update quantity of a cart item."""
        cart = await self.get_or_create_cart(user_id)
        item_result = await self.db.execute(
            select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart.id)
        )
        item = item_result.scalar_one_or_none()
        if not item:
            raise NotFoundException("Cart item not found")

        prod_result = await self.db.execute(select(Product).where(Product.id == item.product_id))
        product = prod_result.scalar_one_or_none()
        if product and product.stock < quantity:
            raise BadRequestException(f"Insufficient stock. Available: {product.stock}")

        item.quantity = quantity
        await self.db.flush()
        return await self._load_cart(cart.id)

    async def remove_item(self, user_id: uuid.UUID, item_id: uuid.UUID) -> Cart:
        """Remove a single item from cart."""
        cart = await self.get_or_create_cart(user_id)
        item_result = await self.db.execute(
            select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart.id)
        )
        item = item_result.scalar_one_or_none()
        if not item:
            raise NotFoundException("Cart item not found")
        await self.db.delete(item)
        await self.db.flush()
        return await self._load_cart(cart.id)

    async def clear_cart(self, user_id: uuid.UUID) -> Cart:
        """Remove all items from cart."""
        cart = await self.get_or_create_cart(user_id)
        for item in list(cart.items):
            await self.db.delete(item)
        await self.db.flush()
        return await self._load_cart(cart.id)
