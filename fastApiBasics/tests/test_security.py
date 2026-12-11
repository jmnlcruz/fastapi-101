import pytest
from jose import jwt

from fastApiBasics import security
from fastApiBasics.config import config


@pytest.mark.parametrize(
    "func, expected",
    [
        (security.access_token_expire_minutes, 30),
        (security.confirmation_token_expire_minutes, 1440),
    ],
)
def test_token_expire_minutes(func: callable, expected: int):
    assert func() == expected


@pytest.mark.parametrize(
    "create_token_func, type",
    [
        (security.create_access_token, "access"),
        (security.create_confirmation_token, "confirmation"),
    ],
)
def test_create_token(create_token_func: callable, type: str):
    token = create_token_func("1234")
    assert {"sub": "1234", "type": type}.items() <= jwt.decode(
        token,
        key=config.JWT_SECRET_KEY,
        algorithms=[security.ALGORITHM],
    ).items()


def test_get_subject_for_token_type_valid_access():
    subject = "test@example.com"
    access_token = security.create_access_token(subject)
    confirmation_token = security.create_confirmation_token(subject)

    assert security.get_subject_for_token_type(access_token, "access") == subject
    assert security.get_subject_for_token_type(confirmation_token, "confirmation") == subject


def test_get_subject_for_token_type_expired(mocker):
    mocker.patch("fastApiBasics.security.access_token_expire_minutes", return_value=-1)
    subject = "test@example.com"
    access_token = security.create_access_token(subject)

    with pytest.raises(security.HTTPException) as exc_info:
        security.get_subject_for_token_type(access_token, "access")

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Token has expired"


def test_get_subject_for_token_type_invalid_token():
    with pytest.raises(security.HTTPException) as exc_info:
        security.get_subject_for_token_type("invalidtoken-123456789", "access")

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid token"


def test_get_subject_for_token_type_missing_sub():
    token = security.create_access_token("1234")
    # Manually remove the "sub" claim from the token payload
    from jose import jwt

    payload = jwt.decode(token, key=config.JWT_SECRET_KEY, algorithms=[security.ALGORITHM])
    payload.pop("sub", None)
    token_missing_sub = jwt.encode(payload, key=config.JWT_SECRET_KEY, algorithm=security.ALGORITHM)

    with pytest.raises(security.HTTPException) as exc_info:
        security.get_subject_for_token_type(token_missing_sub, "access")

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Missing subject in token"


def test_get_subject_for_token_type_wrong_type():
    subject = "test@example.com"
    access_token = security.create_access_token(subject)

    with pytest.raises(security.HTTPException) as exc_info:
        security.get_subject_for_token_type(access_token, "confirmation")

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid token type, expected confirmation"


def test_password_hashes():
    password = "mysecretpassword"
    hashed_password = security.get_password_hash(password)
    assert security.verify_password(password, hashed_password)


@pytest.mark.anyio
async def test_get_user_by_email(registered_user: dict):
    user = await security.get_user_by_email(registered_user["email"])
    assert user["email"] == registered_user["email"]
    assert user["id"] == registered_user["id"]


@pytest.mark.anyio
async def test_get_user_not_found():
    user = await security.get_user_by_email("nonexistent@example.com")
    assert user is None


@pytest.mark.anyio
async def test_authenticate_user(confirmed_user: dict):
    user = await security.authenticate_user(
        email=confirmed_user["email"], password=confirmed_user["password"]
    )
    assert user["email"] == confirmed_user["email"]
    assert user["id"] == confirmed_user["id"]


@pytest.mark.anyio
async def test_authenticate_user_not_found():
    with pytest.raises(security.HTTPException):
        await security.authenticate_user(email="nonexistent@example.com", password="wrongpassword")


@pytest.mark.anyio
async def test_authenticate_user_invalid_password(confirmed_user: dict):
    with pytest.raises(security.HTTPException):
        await security.authenticate_user(email=confirmed_user["email"], password="wrongpassword")


@pytest.mark.anyio
async def test_get_current_user(confirmed_user: dict):
    token = security.create_access_token(confirmed_user["email"])
    user = await security.get_current_user(token)
    assert user["email"] == confirmed_user["email"]
    assert user["id"] == confirmed_user["id"]


@pytest.mark.anyio
async def test_get_current_user_invalid_token():
    with pytest.raises(security.HTTPException):
        await security.get_current_user("invalidtoken-123456789")


@pytest.mark.anyio
async def test_get_current_user_wrong_type_token():
    token = security.create_confirmation_token("1234")
    with pytest.raises(security.HTTPException):
        await security.get_current_user(token)
