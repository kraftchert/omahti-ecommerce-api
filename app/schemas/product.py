import uuid
from decimal import Decimal
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from app.schemas.category import CategoryResponse


class ProductCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    price: Decimal = Field(gt=0, decimal_places=2)
    stock: int = Field(ge=0)
    image_url: Optional[str] = Field(default=None, max_length=500)
    category_id: uuid.UUID


class ProductUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    price: Optional[Decimal] = Field(default=None, gt=0, decimal_places=2)
    stock: Optional[int] = Field(default=None, ge=0)
    image_url: Optional[str] = Field(default=None, max_length=500)
    category_id: Optional[uuid.UUID] = None
    is_active: Optional[bool] = None


class ProductResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str]
    price: Decimal
    stock: int
    image_url: Optional[str]
    is_active: bool
    category: CategoryResponse
    created_at: datetime
    updated_at: datetime


class ProductListResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    name: str
    slug: str
    price: Decimal
    stock: int
    image_url: Optional[str]
    is_active: bool
    category: CategoryResponse
