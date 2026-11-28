import uuid
from decimal import Decimal
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from app.models.order import OrderStatus, PaymentMethod


class ShippingAddress(BaseModel):
    street: str = Field(min_length=5, max_length=200)
    city: str = Field(min_length=2, max_length=100)
    province: str = Field(min_length=2, max_length=100)
    postal_code: str = Field(min_length=4, max_length=10)
    country: str = Field(default="Indonesia", max_length=100)


class CheckoutRequest(BaseModel):
    shipping_address: ShippingAddress
    notes: Optional[str] = Field(default=None, max_length=500)


class PayOrderRequest(BaseModel):
    payment_method: PaymentMethod


class OrderItemResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    product_id: uuid.UUID
    quantity: int
    unit_price: Decimal
    subtotal: Decimal


class OrderResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    order_number: str
    status: OrderStatus
    total_amount: Decimal
    shipping_address: dict
    notes: Optional[str]
    payment_method: Optional[PaymentMethod]
    paid_at: Optional[datetime]
    items: list[OrderItemResponse]
    created_at: datetime
    updated_at: datetime


class OrderSummaryResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    order_number: str
    status: OrderStatus
    total_amount: Decimal
    payment_method: Optional[PaymentMethod]
    paid_at: Optional[datetime]
    created_at: datetime


class PaymentResponse(BaseModel):
    order_number: str
    status: OrderStatus
    payment_method: PaymentMethod
    paid_at: datetime
    message: str


class UpdateOrderStatusRequest(BaseModel):
    status: OrderStatus


class AdminOrderResponse(OrderResponse):
    user_id: uuid.UUID
