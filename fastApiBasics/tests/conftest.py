import os
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient, Response

os.environ["ENV_STATE"] = "test"

from fastApiBasics.database import database, user_table
from fastApiBasics.main import app
from fastApiBasics.tests.helpers import create_post


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
async def db() -> AsyncGenerator:
    #    post_table.clear()
    #    comment_table.clear()
    await database.connect()
    yield database
    await database.disconnect()


@pytest.fixture()
async def async_client() -> AsyncGenerator:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# Create the standard user to use across the testbench
@pytest.fixture()
async def registered_user(async_client: AsyncClient) -> dict:
    user_details = {"email": "test@example.com", "password": "1234"}
    await async_client.post("/api/v1/register", json=user_details)
    query = user_table.select().where(user_table.c.email == user_details["email"])
    user = await database.fetch_one(query)
    user_details["id"] = user["id"]
    return user_details


@pytest.fixture()
async def confirmed_user(async_client: AsyncClient, registered_user: dict) -> dict:
    query = (
        user_table.update()
        .where(user_table.c.email == registered_user["email"])
        .values(confirmed=True)
    )
    await database.execute(query)
    registered_user["confirmed"] = True
    return registered_user


@pytest.fixture()
async def logged_in_token(async_client: AsyncClient, confirmed_user: dict) -> str:
    response = await async_client.post("/api/v1/token", json=confirmed_user)
    response_data = response.json()
    return response_data["access_token"]


@pytest.fixture(autouse=True)
def mock_httpx_client(mocker):
    mocked_client = mocker.patch("fastApiBasics.tasks.httpx.AsyncClient")

    from unittest.mock import Mock

    mocked_async_client = Mock()

    from httpx import Request

    response = Response(status_code=200, content="", request=Request("POST", "http://test"))
    mocked_async_client.post = AsyncMock(return_value=response)
    mocked_client.return_value.__aenter__.return_value = mocked_async_client

    return mocked_async_client


@pytest.fixture()
async def created_post(async_client: AsyncClient, logged_in_token: str) -> dict:
    return await create_post("Test post", async_client, logged_in_token)
