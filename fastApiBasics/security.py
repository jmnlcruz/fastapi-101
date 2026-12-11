import logging
from typing import Annotated, Literal

from fastapi import Depends
from jose import ExpiredSignatureError, JWTError, jwt
from passlib.context import CryptContext

from fastApiBasics.config import config
from fastApiBasics.database import database, user_table

logger = logging.getLogger(__name__)

ALGORITHM = "HS256"
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

from fastapi import HTTPException, status
from fastapi.security import OAuth2PasswordBearer

# OAuth2 password bearer token URL configuration.
# Tell FastAPI to document the token endpoint in the OpenAPI schema.
# oauth2_scheme is the instance of OAuth2PasswordBearer that FastAPI will use
# to extract and validate the token from the request.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


def credential_exception(detail: str = "Could not validate credentials") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


# This function is mockable for testing purposes.
def access_token_expire_minutes() -> int:
    return 30


# This function is mockable for testing purposes.
def confirmation_token_expire_minutes() -> int:
    return 1440


def create_access_token(email: str) -> str:
    from datetime import datetime, timedelta, timezone

    logger.debug("Creating access token", extra={"email": email})
    expire = datetime.now(timezone.utc) + timedelta(minutes=access_token_expire_minutes())
    jwt_data = {"sub": email, "exp": expire, "type": "access"}
    encoded_jwt = jwt.encode(jwt_data, key=config.JWT_SECRET_KEY, algorithm=ALGORITHM)

    return encoded_jwt


def create_confirmation_token(email: str) -> str:
    from datetime import datetime, timedelta, timezone

    logger.debug("Creating confirmation token", extra={"email": email})
    expire = datetime.now(timezone.utc) + timedelta(minutes=confirmation_token_expire_minutes())
    jwt_data = {"sub": email, "exp": expire, "type": "confirmation"}
    encoded_jwt = jwt.encode(jwt_data, key=config.JWT_SECRET_KEY, algorithm=ALGORITHM)

    return encoded_jwt


def get_subject_for_token_type(token: str, type: Literal["access", "confirmation"]) -> str:
    logger.debug("Getting subject for token type", extra={"token": token, "type": type})
    try:
        payload = jwt.decode(token, key=config.JWT_SECRET_KEY, algorithms=[ALGORITHM])
    except ExpiredSignatureError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        ) from e
    except JWTError as e:
        raise credential_exception("Invalid token") from e

    email: str = payload.get("sub")
    if email is None:
        raise credential_exception("Missing subject in token")

    token_type = payload.get("type")
    if token_type is None or token_type != type:
        raise credential_exception(f"Invalid token type, expected {type}")
    return email


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


async def get_user_by_email(email: str):
    logger.debug("Fetching user from database", extra={"email": email})
    query = user_table.select().where(user_table.c.email == email)
    result = await database.fetch_one(query)
    if result:
        return result
    return None


async def authenticate_user(email: str, password: str):
    logger.debug("Authenticating user", extra={"email": email})
    user = await get_user_by_email(email)
    if not user:
        raise credential_exception("Invalid credentials")
    if not verify_password(password, user["hashed_password"]):
        raise credential_exception("Invalid credentials")
    if not user["confirmed"]:
        raise credential_exception("User account is not confirmed")
    return user


async def get_current_user(token: Annotated[str, Depends(oauth2_scheme)]):
    email = get_subject_for_token_type(token, "access")
    user = await get_user_by_email(email)
    if user is None:
        raise credential_exception("Could not find user for this token")
    return user
