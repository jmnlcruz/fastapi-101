import logging
from contextlib import asynccontextmanager

import sentry_sdk
from asgi_correlation_id import CorrelationIdMiddleware
from fastapi import FastAPI, HTTPException
from fastapi.exception_handlers import http_exception_handler

from fastApiBasics.config import config
from fastApiBasics.database import database
from fastApiBasics.logging_conf import configure_logging
from fastApiBasics.routers.post import router as post_router
from fastApiBasics.routers.upload import router as upload_router
from fastApiBasics.routers.user import router as user_router

if config.SENTRY_DSN is not None:
    sentry_sdk.init(
        dsn=config.SENTRY_DSN,
        # Set traces samples rate to 1.0 for full tracing
        traces_sample_rate=1.0,
        # Profile every session, running the profiler while a trace is active
        profile_session_sample_rate=1.0,
        profile_lifecycle="trace",
    )

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logger.info("Starting application...")
    await database.connect()
    yield
    await database.disconnect()
    logger.info("Application stopped.")


app = FastAPI(lifespan=lifespan)
app.add_middleware(CorrelationIdMiddleware)
app.include_router(post_router, prefix="/api/v1", tags=["posts"])
app.include_router(user_router, prefix="/api/v1", tags=["users"])
app.include_router(upload_router, prefix="/api/v1", tags=["uploads"])


def hello(name: str = "world") -> str:
    return f"Hello, {name}!"


@app.exception_handler(HTTPException)
async def http_exception_handler_logging(request, exc: HTTPException):
    logger.error(f"HTTP exception occurred: {exc.status_code} {exc.detail}")
    return await http_exception_handler(request, exc)
