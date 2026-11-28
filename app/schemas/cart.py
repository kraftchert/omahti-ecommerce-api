import uuid
from decimal import Decimal
from pydantic import BaseModel, Field
from app.schemas.product import ProductListResponse


class AddToCartRequest(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(default=1, ge=1, le=100)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=1, le=100)


class CartItemResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    product: ProductListResponse
    quantity: int
    subtotal: Decimal = Decimal("0.00")

    def model_post_init(self, __context) -> None:
        # Calculate subtotal from product price * quantity
        object.__setattr__(self, "subtotal", self.product.price * self.quantity)


class CartResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    items: list[CartItemResponse]
    total: Decimal = Decimal("0.00")

    def model_post_init(self, __context) -> None:
        total = sum((item.product.price * item.quantity for item in self.items), Decimal("0.00"))
        object.__setattr__(self, "total", total)
