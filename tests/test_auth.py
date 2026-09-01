import pytest


TEST_PASSWORD = "Xy#9kL!mN2@bQ"


@pytest.mark.asyncio
async def test_register_user(client):
    response = await client.post(
        "/auth/register",
        json={
            "username": "testuser",
            "email": "test@example.com",
            "password": TEST_PASSWORD,
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert "expires_in" in data


@pytest.mark.asyncio
async def test_login_user(client):
    await client.post(
        "/auth/register",
        json={
            "username": "loginuser",
            "email": "login@example.com",
            "password": TEST_PASSWORD,
        },
    )
    response = await client.post(
        "/auth/login",
        json={"email": "login@example.com", "password": TEST_PASSWORD},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    await client.post(
        "/auth/register",
        json={
            "username": "wrongpwuser",
            "email": "wrongpw@example.com",
            "password": TEST_PASSWORD,
        },
    )
    response = await client.post(
        "/auth/login",
        json={"email": "wrongpw@example.com", "password": "wrongpass"},
    )
    assert response.status_code == 401
