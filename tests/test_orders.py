import pytest
from decimal import Decimal
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User, UserRole
from app.models.category import Category
from app.models.product import Product
from app.models.cart import Cart, CartItem
from app.core.security import hash_password

pytestmark = pytest.mark.asyncio


async def setup_user_with_cart(client: AsyncClient, db_session: AsyncSession) -> tuple[str, User]:
    """Create a user, add a product to their cart, return (token, user)."""
    user = User(
        email="order_tester@example.com",
        hashed_password=hash_password("Order@Test1!"),
        full_name="Order Tester",
        role=UserRole.USER,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)

    category = Category(name="Order Test Cat", slug="order-test-cat", is_active=True)
    db_session.add(category)
    await db_session.flush()

    product = Product(
        name="Order Test Product",
        slug="order-test-product",
        price=Decimal("100000.00"),
        stock=10,
        category_id=category.id,
        is_active=True,
    )
    db_session.add(product)
    await db_session.flush()

    cart = Cart(user_id=user.id)
    db_session.add(cart)
    await db_session.flush()

    cart_item = CartItem(cart_id=cart.id, product_id=product.id, quantity=2)
    db_session.add(cart_item)
    await db_session.flush()

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "order_tester@example.com",
            "password": "Order@Test1!",
        },
    )
    token = login_resp.json()["access_token"]
    return token, user


async def test_checkout_success(client: AsyncClient, db_session: AsyncSession):
    token, _ = await setup_user_with_cart(client, db_session)

    response = await client.post(
        "/api/v1/orders/checkout",
        json={
            "shipping_address": {
                "street": "Jl. Sudirman No. 1",
                "city": "Jakarta",
                "province": "DKI Jakarta",
                "postal_code": "10110",
                "country": "Indonesia",
            }
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "pending"
    assert data["order_number"].startswith("ORD-")
    assert len(data["items"]) == 1
    assert float(data["total_amount"]) == 200000.0


async def test_pay_order_success(client: AsyncClient, db_session: AsyncSession):
    """Test the payment simulation endpoint."""
    token, _ = await setup_user_with_cart(client, db_session)

    checkout_resp = await client.post(
        "/api/v1/orders/checkout",
        json={
            "shipping_address": {
                "street": "Jl. Thamrin No. 10",
                "city": "Jakarta",
                "province": "DKI Jakarta",
                "postal_code": "10230",
            }
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert checkout_resp.status_code == 201
    order_number = checkout_resp.json()["order_number"]

    pay_resp = await client.post(
        f"/api/v1/orders/{order_number}/pay",
        json={"payment_method": "credit_card"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert pay_resp.status_code == 200
    data = pay_resp.json()
    assert data["status"] == "confirmed"
    assert data["payment_method"] == "credit_card"
    assert data["paid_at"] is not None
    assert "Payment successful" in data["message"]


async def test_pay_already_confirmed_order(client: AsyncClient, db_session: AsyncSession):
    """Paying an already-confirmed order should return 400."""
    token, _ = await setup_user_with_cart(client, db_session)

    checkout_resp = await client.post(
        "/api/v1/orders/checkout",
        json={
            "shipping_address": {
                "street": "Jl. Test No. 5",
                "city": "Bandung",
                "province": "Jawa Barat",
                "postal_code": "40115",
            }
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    order_number = checkout_resp.json()["order_number"]

    await client.post(
        f"/api/v1/orders/{order_number}/pay",
        json={"payment_method": "bank_transfer"},
        headers={"Authorization": f"Bearer {token}"},
    )

    pay_again_resp = await client.post(
        f"/api/v1/orders/{order_number}/pay",
        json={"payment_method": "e_wallet"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert pay_again_resp.status_code == 400


async def test_list_my_orders(client: AsyncClient, db_session: AsyncSession):
    token, _ = await setup_user_with_cart(client, db_session)
    response = await client.get(
        "/api/v1/orders/",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert "items" in response.json()


async def test_cancel_order(client: AsyncClient, db_session: AsyncSession):
    token, _ = await setup_user_with_cart(client, db_session)

    checkout_resp = await client.post(
        "/api/v1/orders/checkout",
        json={
            "shipping_address": {
                "street": "Jl. Cancel No. 99",
                "city": "Surabaya",
                "province": "Jawa Timur",
                "postal_code": "60271",
            }
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    order_number = checkout_resp.json()["order_number"]

    cancel_resp = await client.post(
        f"/api/v1/orders/{order_number}/cancel",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"
