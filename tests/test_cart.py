import pytest
from decimal import Decimal
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.category import Category
from app.models.product import Product

pytestmark = pytest.mark.asyncio


async def create_sample_product(db_session: AsyncSession, stock: int = 10) -> Product:
    cat = Category(name="Cart Cat", slug="cart-cat", is_active=True)
    db_session.add(cat)
    await db_session.flush()

    product = Product(
        name="Cart Product",
        slug="cart-product",
        price=Decimal("50000.00"),
        stock=stock,
        category_id=cat.id,
        is_active=True,
    )
    db_session.add(product)
    await db_session.flush()
    return product


async def test_cart_flow(client: AsyncClient, db_session: AsyncSession, user_token: str):
    product = await create_sample_product(db_session, stock=10)
    headers = {"Authorization": f"Bearer {user_token}"}

    # Empty cart
    resp = await client.get("/api/v1/cart/", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["items"] == []
    assert float(resp.json()["total"]) == 0.0

    # Add item
    add_resp = await client.post(
        "/api/v1/cart/items",
        json={"product_id": str(product.id), "quantity": 2},
        headers=headers,
    )
    assert add_resp.status_code == 201
    cart_data = add_resp.json()
    assert len(cart_data["items"]) == 1
    assert float(cart_data["total"]) == 100000.0
    item_id = cart_data["items"][0]["id"]

    # Update item qty
    upd_resp = await client.patch(
        f"/api/v1/cart/items/{item_id}",
        json={"quantity": 3},
        headers=headers,
    )
    assert upd_resp.status_code == 200
    assert float(upd_resp.json()["total"]) == 150000.0

    # Remove item
    del_resp = await client.delete(f"/api/v1/cart/items/{item_id}", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["items"] == []


async def test_add_to_cart_insufficient_stock(
    client: AsyncClient, db_session: AsyncSession, user_token: str
):
    product = await create_sample_product(db_session, stock=2)
    resp = await client.post(
        "/api/v1/cart/items",
        json={"product_id": str(product.id), "quantity": 5},
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 400
    assert "Insufficient stock" in resp.json()["detail"]
