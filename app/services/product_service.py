import uuid
from decimal import Decimal
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_
from sqlalchemy.orm import selectinload
from app.models.product import Product
from app.models.category import Category
from app.schemas.product import ProductCreateRequest, ProductUpdateRequest
from app.utils.exceptions import NotFoundException, ConflictException
from app.utils.slug import slugify


class ProductService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def _get_category_or_404(self, category_id: uuid.UUID) -> Category:
        result = await self.db.execute(
            select(Category).where(Category.id == category_id, Category.is_active == True)
        )
        category = result.scalar_one_or_none()
        if not category:
            raise NotFoundException("Category not found or inactive")
        return category

    async def _ensure_unique_slug(self, base_slug: str, exclude_id: Optional[uuid.UUID] = None) -> str:
        """Generate a unique slug, appending a suffix if needed."""
        slug = base_slug
        counter = 1
        while True:
            stmt = select(Product).where(Product.slug == slug)
            if exclude_id:
                stmt = stmt.where(Product.id != exclude_id)
            result = await self.db.execute(stmt)
            if not result.scalar_one_or_none():
                return slug
            slug = f"{base_slug}-{counter}"
            counter += 1

    async def list_products(
        self,
        page: int = 1,
        limit: int = 20,
        search: Optional[str] = None,
        category_slug: Optional[str] = None,
        min_price: Optional[Decimal] = None,
        max_price: Optional[Decimal] = None,
        sort_by: str = "created_at",
        order: str = "desc",
        active_only: bool = True,
    ) -> tuple[list[Product], int]:
        stmt = select(Product)
        count_stmt = select(func.count(Product.id))

        # Filters — all parameterized via SQLAlchemy (safe from SQL injection)
        filters = []
        if active_only:
            filters.append(Product.is_active == True)
        if search:
            filters.append(
                or_(
                    Product.name.ilike(f"%{search}%"),
                    Product.description.ilike(f"%{search}%"),
                )
            )
        if category_slug:
            stmt = stmt.join(Category, Product.category_id == Category.id)
            count_stmt = count_stmt.join(Category, Product.category_id == Category.id)
            filters.append(Category.slug == category_slug)
        if min_price is not None:
            filters.append(Product.price >= min_price)
        if max_price is not None:
            filters.append(Product.price <= max_price)

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        # Sorting — whitelist allowed columns to prevent injection
        allowed_sort = {"created_at", "price", "name", "stock"}
        sort_column = sort_by if sort_by in allowed_sort else "created_at"
        col = getattr(Product, sort_column)
        stmt = stmt.order_by(col.asc() if order == "asc" else col.desc())

        # Pagination
        offset = (page - 1) * limit
        stmt = stmt.offset(offset).limit(limit)

        products_result = await self.db.execute(stmt)
        products = list(products_result.scalars().all())

        count_result = await self.db.execute(count_stmt)
        total = count_result.scalar_one()

        return products, total

    async def get_by_slug(self, slug: str) -> Product:
        result = await self.db.execute(
            select(Product).where(Product.slug == slug, Product.is_active == True)
        )
        product = result.scalar_one_or_none()
        if not product:
            raise NotFoundException(f"Product '{slug}' not found")
        return product

    async def get_by_id(self, product_id: uuid.UUID) -> Product:
        result = await self.db.execute(select(Product).where(Product.id == product_id))
        product = result.scalar_one_or_none()
        if not product:
            raise NotFoundException("Product not found")
        return product

    async def create(self, data: ProductCreateRequest) -> Product:
        await self._get_category_or_404(data.category_id)
        base_slug = slugify(data.name)
        slug = await self._ensure_unique_slug(base_slug)

        product = Product(
            name=data.name,
            slug=slug,
            description=data.description,
            price=data.price,
            stock=data.stock,
            image_url=data.image_url,
            category_id=data.category_id,
        )
        self.db.add(product)
        await self.db.flush()
        await self.db.refresh(product)
        return product

    async def update(self, product_id: uuid.UUID, data: ProductUpdateRequest) -> Product:
        product = await self.get_by_id(product_id)

        if data.name is not None:
            base_slug = slugify(data.name)
            product.slug = await self._ensure_unique_slug(base_slug, exclude_id=product_id)
            product.name = data.name
        if data.description is not None:
            product.description = data.description
        if data.price is not None:
            product.price = data.price
        if data.stock is not None:
            product.stock = data.stock
        if data.image_url is not None:
            product.image_url = data.image_url
        if data.category_id is not None:
            await self._get_category_or_404(data.category_id)
            product.category_id = data.category_id
        if data.is_active is not None:
            product.is_active = data.is_active

        await self.db.flush()
        await self.db.refresh(product)
        return product

    async def delete(self, product_id: uuid.UUID) -> None:
        product = await self.get_by_id(product_id)
        await self.db.delete(product)
