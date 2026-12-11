from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class BaseConfig(BaseSettings):
    ENV_STATE: str | None = None

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")


class GlobalConfig(BaseConfig):
    DATABASE_URL: str | None = None
    DB_FORCE_ROLL_BACK: bool = False
    LOGTAIL_API_KEY: str | None = None
    LOGTAIL_API_HOST: str | None = None
    JWT_SECRET_KEY: str | None = None
    MAILGUN_DOMAIN: str | None = None
    MAILGUN_API_KEY: str | None = None
    B2_KEY_ID: str | None = None
    B2_APPLICATION_KEY: str | None = None
    B2_BUCKET_NAME: str | None = None
    DEEPAI_API_KEY: str | None = None
    SENTRY_DSN: str | None = None


class DevConfig(GlobalConfig):
    model_config = SettingsConfigDict(env_prefix="DEV_")


class ProdConfig(GlobalConfig):
    model_config = SettingsConfigDict(env_prefix="PROD_")


class TestConfig(GlobalConfig):
    DATABASE_URL: str = "sqlite:///test.db"
    DB_FORCE_ROLL_BACK: bool = True

    model_config = SettingsConfigDict(env_prefix="TEST_")


@lru_cache
def get_config(env_state: str | None = None) -> GlobalConfig:
    configs = {
        "dev": DevConfig,
        "prod": ProdConfig,
        "test": TestConfig,
    }

    return configs[env_state]()


config = get_config(BaseConfig().ENV_STATE)
