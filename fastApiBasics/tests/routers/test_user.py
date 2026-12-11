import pytest
from fastapi import BackgroundTasks
from httpx import AsyncClient


async def register_user(async_client: AsyncClient, email: str, password: str) -> dict:
    return await async_client.post(
        "/api/v1/register",
        json={
            "email": email,
            "password": password,
        },
    )


@pytest.mark.anyio
async def test_register_user(async_client: AsyncClient):
    email = "test@example.com"
    password = "1234"
    response = await register_user(async_client, email, password)
    assert response.status_code == 201
    assert "User registered successfully" in response.json()["detail"]


@pytest.mark.anyio
async def test_register_user_already_exists(async_client: AsyncClient, registered_user: dict):
    email = registered_user["email"]
    password = "1234"
    response = await register_user(async_client, email, password)
    assert response.status_code == 400
    assert "Email already registered" in response.json()["detail"]


@pytest.mark.anyio
async def test_login_user_not_exist(async_client: AsyncClient):
    email = "nonexistent@example.com"
    password = "1234"
    response = await async_client.post(
        "/api/v1/token",
        json={
            "email": email,
            "password": password,
        },
    )
    assert response.status_code == 401


@pytest.mark.anyio
async def test_login_user_success(async_client: AsyncClient, confirmed_user: dict):
    email = confirmed_user["email"]
    password = confirmed_user["password"]
    response = await async_client.post(
        "/api/v1/token",
        json={
            "email": email,
            "password": password,
        },
    )
    assert response.status_code == 200
    assert "access_token" in response.json()
    assert response.json()["token_type"] == "bearer"


@pytest.mark.anyio
async def test_login_user_not_confirmed(async_client: AsyncClient, registered_user: dict):
    email = registered_user["email"]
    password = registered_user["password"]
    response = await async_client.post(
        "/api/v1/token",
        json={
            "email": email,
            "password": password,
        },
    )
    assert response.status_code == 401


@pytest.mark.anyio
async def test_confirm_user(async_client: AsyncClient, mocker):

    # spy = mocker.spy(tasks, "send_user_registration_email")
    spy = mocker.spy(BackgroundTasks, "add_task")

    response = await register_user(async_client, "newuser@example.com", "1234")
    # spy.assert_called_once()

    confirmation_url = spy.call_args[1]["confirmation_url"]
    response = await async_client.get(confirmation_url)
    assert response.status_code == 200
    assert "User confirmed" in response.json()["detail"]


@pytest.mark.anyio
async def test_confirm_user_invalid_token(async_client: AsyncClient):
    invalid_confirmation_url = "/api/v1/confirm/invalidtoken"
    response = await async_client.get(invalid_confirmation_url)
    assert response.status_code == 401
    assert "Invalid token" in response.json()["detail"]


@pytest.mark.anyio
async def test_confirm_user_expired_token(async_client: AsyncClient, mocker):
    mocker.patch("fastApiBasics.security.confirmation_token_expire_minutes", return_value=-1)
    # spy = mocker.spy(tasks, "send_user_registration_email")
    spy = mocker.spy(BackgroundTasks, "add_task")

    response = await register_user(async_client, "expireduser@example.com", "1234")

    confirmation_url = spy.call_args[1]["confirmation_url"]

    response = await async_client.get(confirmation_url)
    assert response.status_code == 401
    assert "Token has expired" in response.json()["detail"]
