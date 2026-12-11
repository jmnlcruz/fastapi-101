import pytest
from httpx import AsyncClient

from fastApiBasics import security
from fastApiBasics.tests.helpers import create_comment, create_like, create_post


@pytest.fixture()
def mock_generate_cute_creature_api(mocker):
    return mocker.patch(
        "fastApiBasics.tasks._generate_cute_creature_api",
        return_value={"output_url": "http://example.net/image.jpg"},
    )


@pytest.fixture()
async def created_comment(
    async_client: AsyncClient, created_post: dict, logged_in_token: str
) -> dict:
    return await create_comment("Test comment", created_post["id"], async_client, logged_in_token)


@pytest.fixture()
async def created_like(async_client: AsyncClient, created_post: dict, logged_in_token: str) -> dict:
    return await create_like(created_post["id"], async_client, logged_in_token)


async def test_create_post(async_client: AsyncClient, logged_in_token: str, confirmed_user):
    body = "Test post"

    response = await async_client.post(
        "/api/v1/post",
        json={"body": body},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )

    assert response.status_code == 201
    assert {
        "body": body,
        "id": 1,
        "user_id": confirmed_user["id"],
        "image_url": None,
    }.items() <= response.json().items()


@pytest.mark.anyio
async def test_create_post_with_prompt(
    async_client: AsyncClient,
    logged_in_token: str,
    mock_generate_cute_creature_api,
):
    body = "Test post"

    response = await async_client.post(
        "/api/v1/post?prompt=cute creature",
        json={"body": body},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )

    assert response.status_code == 201
    assert {
        "body": body,
        "id": 1,
        "image_url": None,
    }.items() <= response.json().items()
    mock_generate_cute_creature_api.assert_called_once()


async def test_like_post(
    async_client: AsyncClient, created_post: dict, logged_in_token: str, confirmed_user: dict
):
    post_id = created_post["id"]

    response = await async_client.post(
        "/api/v1/like",
        json={"post_id": post_id},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )
    assert response.status_code == 201
    assert {
        "post_id": post_id,
        "id": 1,
        "user_id": confirmed_user["id"],
    }.items() <= response.json().items()


async def test_create_post_expired_token(async_client: AsyncClient, confirmed_user: dict, mocker):
    mocker.patch("fastApiBasics.security.access_token_expire_minutes", return_value=-1)

    expired_token = security.create_access_token(confirmed_user["email"])

    response = await async_client.post(
        "/api/v1/post",
        json={"body": "Test post"},
        headers={"Authorization": f"Bearer {expired_token}"},
    )

    assert response.status_code == 401
    assert "Token has expired" in response.json()["detail"]


async def test_create_post_missing_data(async_client: AsyncClient, logged_in_token: str):
    response = await async_client.post(
        "/api/v1/post",
        json={},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )

    assert response.status_code == 422


async def test_get_all_posts(
    async_client: AsyncClient, logged_in_token: str, confirmed_user: dict, created_post: dict
):
    response = await async_client.get("/api/v1/post")

    assert response.status_code == 200
    assert {"likes": 0, **created_post} in response.json()


@pytest.mark.parametrize(
    "sorting, expected_order",
    [
        ("newest_desc", [2, 1]),
        ("oldest_asc", [1, 2]),
        ("likes_desc", [2, 1]),
    ],
)
async def test_get_all_posts_sorting(
    async_client: AsyncClient,
    created_post: dict,
    created_like: dict,
    logged_in_token: str,
    sorting: str,
    expected_order: list[int],
):

    post2 = await create_post("Test post 2", async_client, logged_in_token)
    await create_like(post2["id"], async_client, logged_in_token)
    await create_like(post2["id"], async_client, logged_in_token)

    response = await async_client.get("/api/v1/post", params={"sorting": sorting})
    assert response.status_code == 200

    data = response.json()
    assert [post["id"] for post in data] == expected_order


async def test_get_all_posts_sorting_wrong_sorting(
    async_client: AsyncClient,
    created_post: dict,
    logged_in_token: str,
):
    response = await async_client.get("/api/v1/post", params={"sorting": "wrong_sorting"})
    assert response.status_code == 422


async def test_create_comment(
    async_client: AsyncClient, created_post: dict, logged_in_token: str, confirmed_user: dict
):
    body = "Test comment"
    post_id = created_post["id"]

    response = await async_client.post(
        "/api/v1/comment",
        json={"body": body, "post_id": post_id},
        headers={"Authorization": f"Bearer {logged_in_token}"},
    )

    assert response.status_code == 201
    assert {
        "body": body,
        "post_id": post_id,
        "id": 1,
        "user_id": confirmed_user["id"],
    }.items() <= response.json().items()


async def test_get_comments_on_post(
    async_client: AsyncClient, created_post: dict, created_comment: dict
):
    post_id = created_post["id"]

    response = await async_client.get(f"/api/v1/post/{post_id}/comment")

    assert response.status_code == 200
    assert created_comment in response.json()


async def test_get_comments_on_post_empty(async_client: AsyncClient, created_post: dict):
    post_id = created_post["id"]

    response = await async_client.get(f"/api/v1/post/{post_id}/comment")

    assert response.status_code == 200
    assert response.json() == []


async def test_get_comments_on_post_not_found(async_client: AsyncClient):
    post_id = 999

    response = await async_client.get(f"/api/v1/post/{post_id}/comment")

    assert response.status_code == 404
    assert response.json() == {"detail": "Post not found"}


async def test_get_post_with_comments(
    async_client: AsyncClient, created_post: dict, created_comment: dict
):
    post_id = created_post["id"]

    response = await async_client.get(f"/api/v1/post/{post_id}")

    assert response.status_code == 200
    assert response.json() == {
        "post": {"likes": 0, **created_post},
        "comments": [created_comment],
    }
