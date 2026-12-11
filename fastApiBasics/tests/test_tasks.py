import pytest
from databases import Database
from httpx import Request, Response

import fastApiBasics.tasks
from fastApiBasics.database import post_table


@pytest.mark.anyio
async def test_send_simple_email(mock_httpx_client):
    await fastApiBasics.tasks.send_simple_email("test@example.com", "Test Subject", "Test Body")
    mock_httpx_client.post.assert_called_once()


@pytest.mark.anyio
async def test_send_simple_email_api_error(mock_httpx_client):
    mock_httpx_client.post.return_value = Response(
        status_code=400, content=b"", request=Request("POST", "http://test")
    )
    with pytest.raises(fastApiBasics.tasks.APIResponseError):
        await fastApiBasics.tasks.send_simple_email("test@example.com", "Test Subject", "Test Body")


@pytest.mark.anyio
async def test_generate_cute_creature_api_success(mock_httpx_client):
    json_data = {"output_url": "https://example.com/image.jpg"}

    mock_httpx_client.post.return_value = Response(
        status_code=200,
        json=json_data,
        request=Request("POST", "//"),
    )

    result = await fastApiBasics.tasks._generate_cute_creature_api(
        "A blue british shorthair cat is sitting on a couch"
    )

    assert result == json_data


@pytest.mark.anyio
async def test_generate_cute_creature_api_server_error(mock_httpx_client):
    mock_httpx_client.post.return_value = Response(
        status_code=500,
        content=b"",
        request=Request("POST", "//"),
    )
    with pytest.raises(
        fastApiBasics.tasks.APIResponseError,
        match="DeepAI API returned invalid JSON",
    ):
        await fastApiBasics.tasks._generate_cute_creature_api(
            "A blue british shorthair cat is sitting on a couch"
        )


@pytest.mark.anyio
async def test_generate_cute_creature_api_json_error(mock_httpx_client):
    mock_httpx_client.post.return_value = Response(
        status_code=200,
        content=b"invalid json",
        request=Request("POST", "//"),
    )
    with pytest.raises(
        fastApiBasics.tasks.APIResponseError,
        match="DeepAI API returned invalid JSON",
    ):
        await fastApiBasics.tasks._generate_cute_creature_api(
            "A blue british shorthair cat is sitting on a couch"
        )


@pytest.mark.anyio
async def test_generate_and_add_to_post_success(
    mock_httpx_client,
    created_post: dict,
    confirmed_user: dict,
    db: Database,
):
    json_data = {"output_url": "https://example.com/image.jpg"}

    mock_httpx_client.post.return_value = Response(
        status_code=200,
        json=json_data,
        request=Request("POST", "//"),
    )

    await fastApiBasics.tasks.generate_and_add_to_post(
        confirmed_user["email"],
        created_post["id"],
        "/post/1",
        database=db,
        prompt="A blue british shorthair cat is sitting on a couch",
    )

    query = post_table.select().where(post_table.c.id == created_post["id"])
    post = await db.fetch_one(query)
    assert post is not None
    assert post["image_url"] == "https://example.com/image.jpg"
