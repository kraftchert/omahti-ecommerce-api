import pytest
from httpx import AsyncClient
from app.core.config import settings

pytestmark = pytest.mark.asyncio


async def test_register_success_debug_token(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "DEBUG", True)
    monkeypatch.setattr(settings, "RESEND_API_KEY", "")

    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "newuser@example.com",
            "password": "NewUser@1!",
            "full_name": "New User",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert "Registration successful" in body["message"]
    assert body["debug_token"] is not None

    # Verify email using the returned debug token
    verify_resp = await client.get(f"/api/v1/auth/verify-email?token={body['debug_token']}")
    assert verify_resp.status_code == 200
    assert "verified successfully" in verify_resp.json()["message"]


async def test_register_duplicate_email(client: AsyncClient, registered_user: dict):
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": registered_user["email"],
            "password": "Another@Pass1!",
            "full_name": "Duplicate",
        },
    )
    assert response.status_code == 409


async def test_register_weak_password(client: AsyncClient):
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "weak@example.com",
            "password": "password",
            "full_name": "Weak Password",
        },
    )
    assert response.status_code == 422


async def test_login_success(client: AsyncClient, registered_user: dict):
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": registered_user["email"],
            "password": registered_user["password"],
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


async def test_login_wrong_password(client: AsyncClient, registered_user: dict):
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": registered_user["email"],
            "password": "WrongPassword@1!",
        },
    )
    assert response.status_code == 401


async def test_get_me(client: AsyncClient, user_token: str):
    response = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code == 200
    assert response.json()["email"] == "testuser@example.com"


async def test_get_me_unauthenticated(client: AsyncClient):
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401


async def test_logout(client: AsyncClient, user_token: str):
    response = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert response.status_code == 200
    assert "Logged out" in response.json()["message"]


async def test_refresh_token(client: AsyncClient, registered_user: dict):
    login_response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": registered_user["email"],
            "password": registered_user["password"],
        },
    )
    refresh_token = login_response.json()["refresh_token"]

    response = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert response.status_code == 200
    assert "access_token" in response.json()


async def test_forgot_and_reset_password(client: AsyncClient, registered_user: dict, monkeypatch):
    monkeypatch.setattr(settings, "DEBUG", True)
    monkeypatch.setattr(settings, "RESEND_API_KEY", "")

    forgot_resp = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": registered_user["email"]},
    )
    assert forgot_resp.status_code == 200
    reset_token = forgot_resp.json()["debug_token"]
    assert reset_token is not None

    reset_resp = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "NewReset@Pass1!"},
    )
    assert reset_resp.status_code == 200

    # Login with new password
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": registered_user["email"], "password": "NewReset@Pass1!"},
    )
    assert login_resp.status_code == 200
