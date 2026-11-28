"""
seed.py — Database seeder for OMAHTI E-Commerce API.

Creates:
  - 1 Admin user   : admin@omahti.dev  / Admin@123!
  - 1 Regular user : user@omahti.dev   / User@123!
  - 5 Categories   : Electronics, Fashion, Food & Beverage, Sports, Books
  - 5 Products     : 1 per category

Usage (inside Docker):
    docker compose exec api python seed.py

Usage (local):
    python seed.py
"""

import asyncio
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.models.category import Category
from app.models.product import Product
from app.utils.slug import slugify


ADMIN = {
    "email": "admin@omahti.dev",
    "password": "Admin@123!",
    "full_name": "OMAHTI Admin",
    "phone": "+6281234567890",
    "role": UserRole.ADMIN,
}

REGULAR_USER = {
    "email": "user@omahti.dev",
    "password": "User@123!",
    "full_name": "John Doe",
    "phone": "+6289876543210",
    "role": UserRole.USER,
}

CATEGORIES = [
    {"name": "Electronics", "description": "Gadgets, devices, and tech accessories"},
    {"name": "Fashion", "description": "Clothing, shoes, bags, and accessories"},
    {"name": "Food & Beverage", "description": "Snacks, drinks, and gourmet products"},
    {"name": "Sports", "description": "Equipment and apparel for sports and fitness"},
    {"name": "Books", "description": "Fiction, non-fiction, textbooks, and more"},
]

PRODUCTS = [
    {
        "category": "Electronics",
        "name": "Wireless Noise-Cancelling Headphones",
        "description": (
            "Premium over-ear headphones with active noise cancellation, "
            "30-hour battery life, and Hi-Res Audio certification. "
            "Perfect for travel, work from home, and immersive listening."
        ),
        "price": Decimal("1299000.00"),
        "stock": 50,
        "image_url": "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=400",
    },
    {
        "category": "Fashion",
        "name": "Classic Slim-Fit Chino Pants",
        "description": (
            "Versatile slim-fit chino pants crafted from stretch-cotton blend. "
            "Available in multiple colors. Machine washable. "
            "Great for casual and semi-formal occasions."
        ),
        "price": Decimal("299000.00"),
        "stock": 150,
        "image_url": "https://images.unsplash.com/photo-1473966968600-fa801b869a1a?w=400",
    },
    {
        "category": "Food & Beverage",
        "name": "Arabica Single-Origin Coffee Beans 250g",
        "description": (
            "Light-to-medium roast Arabica beans from the highlands of Aceh, Indonesia. "
            "Tasting notes: chocolate, brown sugar, citrus. "
            "Freshly roasted and vacuum-sealed."
        ),
        "price": Decimal("95000.00"),
        "stock": 200,
        "image_url": "https://images.unsplash.com/photo-1447933601403-0c6688de566e?w=400",
    },
    {
        "category": "Sports",
        "name": "Professional Badminton Racket",
        "description": (
            "Carbon fiber badminton racket with isometric head shape. "
            "Balanced weight (85g) for both attack and defense play. "
            "Includes carrying bag and 2 extra strings."
        ),
        "price": Decimal("450000.00"),
        "stock": 75,
        "image_url": "https://images.unsplash.com/photo-1626224583764-f87db24ac4ea?w=400",
    },
    {
        "category": "Books",
        "name": "Clean Code: A Handbook of Agile Software Craftsmanship",
        "description": (
            "By Robert C. Martin. A must-read for software engineers. "
            "Covers principles, patterns, and practices for writing clean, "
            "maintainable, and professional code. Paperback, 431 pages."
        ),
        "price": Decimal("185000.00"),
        "stock": 100,
        "image_url": "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=400",
    },
]


async def seed_user(db: AsyncSession, data: dict) -> User:
    """Insert a user if not already present (idempotent)."""
    result = await db.execute(select(User).where(User.email == data["email"]))
    existing = result.scalar_one_or_none()
    if existing:
        print(f"  [skip] User already exists: {data['email']}")
        return existing

    user = User(
        email=data["email"],
        hashed_password=hash_password(data["password"]),
        full_name=data["full_name"],
        phone=data.get("phone"),
        role=data["role"],
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    await db.flush()
    print(f"  [ok]   Created user: {data['email']} (role={data['role'].value})")
    return user


async def seed_category(db: AsyncSession, data: dict) -> Category:
    """Insert a category if not already present (idempotent)."""
    slug = slugify(data["name"])
    result = await db.execute(select(Category).where(Category.slug == slug))
    existing = result.scalar_one_or_none()
    if existing:
        print(f"  [skip] Category already exists: {data['name']}")
        return existing

    category = Category(
        name=data["name"],
        slug=slug,
        description=data.get("description"),
        is_active=True,
    )
    db.add(category)
    await db.flush()
    print(f"  [ok]   Created category: {data['name']} (slug={slug})")
    return category


async def seed_product(db: AsyncSession, product_data: dict, category_map: dict[str, Category]) -> None:
    """Insert a product if not already present (idempotent)."""
    slug = slugify(product_data["name"])
    result = await db.execute(select(Product).where(Product.slug == slug))
    if result.scalar_one_or_none():
        print(f"  [skip] Product already exists: {product_data['name']}")
        return

    category = category_map.get(product_data["category"])
    if not category:
        print(f"  [err]  Category '{product_data['category']}' not found")
        return

    product = Product(
        name=product_data["name"],
        slug=slug,
        description=product_data.get("description"),
        price=product_data["price"],
        stock=product_data["stock"],
        image_url=product_data.get("image_url"),
        category_id=category.id,
        is_active=True,
    )
    db.add(product)
    await db.flush()
    price_fmt = f"Rp {product_data['price']:,.0f}"
    print(f"  [ok]   Created product: {product_data['name']} ({price_fmt}, stock={product_data['stock']})")


async def run_seed() -> None:
    """Main seeder entry point."""
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    print("\nStarting database seeding...\n")

    async with AsyncSessionLocal() as db:
        try:
            print("Seeding users...")
            await seed_user(db, ADMIN)
            await seed_user(db, REGULAR_USER)

            print("\nSeeding categories...")
            category_map: dict[str, Category] = {}
            for cat_data in CATEGORIES:
                category = await seed_category(db, cat_data)
                category_map[cat_data["name"]] = category

            print("\nSeeding products...")
            for product_data in PRODUCTS:
                await seed_product(db, product_data, category_map)

            await db.commit()
            print("\nSeeding completed successfully!")
            print("=" * 55)
            print("  Seed Credentials Summary")
            print("=" * 55)
            print(f"  Admin  : {ADMIN['email']} / {ADMIN['password']}")
            print(f"  User   : {REGULAR_USER['email']} / {REGULAR_USER['password']}")
            print(f"  Categories: {len(CATEGORIES)} | Products: {len(PRODUCTS)}")
            print("=" * 55)
        except Exception as e:
            await db.rollback()
            print(f"\nSeeding failed: {e}")
            raise
        finally:
            await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run_seed())
