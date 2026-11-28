import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.category import Category
from app.models.user import User, UserRole
from app.core.security import hash_password
from app.utils.slug import slugify

pytestmark = pytest.mark.asyncio


async def create_test_category(db_session: AsyncSession, name: str = "Test Category") -> Category:
    category = Category(name=name, slug=slugify(name), is_active=True)
    db_session.add(category)
    await db_session.flush()
    return category


async def create_admin_token(client: AsyncClient, db_session: AsyncSession) -> str:
    admin = User(
        email="admin_prod_test@example.com",
        hashed_password=hash_password("Admin@Test1!"),
        full_name="Admin Test",
        role=UserRole.ADMIN,
        is_active=True,
        is_verified=True,
    )
    db_session.add(admin)
    await db_session.flush()

    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "admin_prod_test@example.com",
            "password": "Admin@Test1!",
        },
    )
    return response.json()["access_token"]


async def test_list_products_empty(client: AsyncClient):
    response = await client.get("/api/v1/products/")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert isinstance(data["items"], list)


async def test_create_product_as_admin(client: AsyncClient, db_session: AsyncSession):
    admin_token = await create_admin_token(client, db_session)
    category = await create_test_category(db_session, "Electronics Test")

    response = await client.post(
        "/api/v1/products/",
        json={
            "name": "Test Laptop",
            "description": "A test laptop product",
            "price": "15000000.00",
            "stock": 10,
            "category_id": str(category.id),
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Laptop"
    assert data["slug"] == "test-laptop"
    assert float(data["price"]) == 15000000.00


async def test_create_product_forbidden_for_regular_user(
    client: AsyncClient, db_session: AsyncSession, user_token: str
):
    category = await create_test_category(db_session, "Forbidden Category")
    response = await client.post(
        "/api/v1/products/",
        json={
            "name": "Sneaky Product",
            "price": "100.00",
            "stock": 1,
            "category_id": str(category.id),
        },
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code == 403


async def test_get_product_by_slug(client: AsyncClient, db_session: AsyncSession):
    admin_token = await create_admin_token(client, db_session)
    category = await create_test_category(db_session, "Slug Test Category")

    create_resp = await client.post(
        "/api/v1/products/",
        json={
            "name": "Unique Slug Product",
            "price": "50000.00",
            "stock": 5,
            "category_id": str(category.id),
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    slug = create_resp.json()["slug"]

    response = await client.get(f"/api/v1/products/{slug}")
    assert response.status_code == 200
    assert response.json()["slug"] == slug


async def test_product_search_and_filter(client: AsyncClient, db_session: AsyncSession):
    admin_token = await create_admin_token(client, db_session)
    category = await create_test_category(db_session, "Filter Cat")

    await client.post(
        "/api/v1/products/",
        json={
            "name": "Gaming Mouse",
            "price": "350000.00",
            "stock": 20,
            "category_id": str(category.id),
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )

    resp = await client.get("/api/v1/products/?search=Gaming&min_price=100000&max_price=500000")
    assert resp.status_code == 200
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["name"] == "Gaming Mouse"


async def test_product_pagination(client: AsyncClient):
    response = await client.get("/api/v1/products/?page=1&limit=5")
    assert response.status_code == 200
    data = response.json()
    assert data["limit"] == 5
    assert data["page"] == 1
