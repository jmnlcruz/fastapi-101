import logging
from logging.config import dictConfig

from fastApiBasics.config import DevConfig, config


class EmailObfuscationFilter(logging.Filter):
    def __init__(self, name: str = "", obfuscated_length: int = 3) -> None:
        super().__init__(name)
        self.obfuscated_length = obfuscated_length

    def filter(self, record: logging.LogRecord) -> bool:
        # logger.debug(message, extra={"email":"bob@example.net"})
        # Obfuscate email addresses in log records for privacy
        if hasattr(record, "email"):
            record.email = self.obfuscated(record.email)
        else:
            record.email = "-"
        return True

    def obfuscated(self, email: str) -> str:
        characters = email[: self.obfuscated_length]
        return (
            characters
            + "*" * (len(email) - self.obfuscated_length - len(email.split("@")[-1]))
            + email.split("@")[-1]
        )


def configure_logging():
    # Build handlers dict dynamically to avoid NoneType errors
    handlers_config = {
        "default": {
            "class": "rich.logging.RichHandler",
            "level": "DEBUG",
            "formatter": "console",
            "filters": ["correlation_id", "email_obfuscation"],
        },
        "rotating_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "level": "DEBUG",
            "formatter": "file",
            "filename": "fastApiBasics.log",
            "maxBytes": 1024 * 1024,  # 1 MB
            "backupCount": 5,  # How many backup files to keep
            "encoding": "utf8",
            "filters": ["correlation_id", "email_obfuscation"],
        },
    }

    # Only add logtail if credentials are available
    handlers_list = ["default", "rotating_file"]
    if config.LOGTAIL_API_KEY and config.LOGTAIL_API_HOST:
        handlers_config["logtail"] = {
            "class": "logtail.LogtailHandler",
            "source_token": config.LOGTAIL_API_KEY,
            "host": config.LOGTAIL_API_HOST,
            "level": "DEBUG",
            "formatter": "file",
            "flush_interval": 1,
            "check_interval": 0.1,
            "drop_extra_events": True,
            "filters": ["correlation_id", "email_obfuscation"],
        }
        handlers_list.append("logtail")

    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "filters": {
                "correlation_id": {
                    "()": "asgi_correlation_id.log_filters.CorrelationIdFilter",
                    "uuid_length": 8 if isinstance(config, DevConfig) else 32,
                    "default_value": "-",
                },
                "email_obfuscation": {
                    "()": "fastApiBasics.logging_conf.EmailObfuscationFilter",
                    "obfuscated_length": 3 if isinstance(config, DevConfig) else 0,
                },
            },
            "formatters": {
                "console": {
                    "class": "logging.Formatter",
                    "datefmt": "%Y-%m-%d %H:%M:%S",
                    "format": "(%(correlation_id)s) %(name)s - %(lineno)d - %(email)s - %(message)s",
                },
                "file": {
                    # "class": "logging.Formatter",
                    "class": "pythonjsonlogger.jsonlogger.JsonFormatter",
                    "datefmt": "%Y-%m-%d %H:%M:%S",
                    # "format": "%(asctime)s.%(msecs)03dZ | %(levelname)-8s | [%(correlation_id)s] %(name)s:%(lineno)d - %(message)s",
                    "format": "%(asctime)s %(msecs)03d %(levelname)-8s %(correlation_id)s %(name)s %(lineno)d  %(message)s",
                },
            },
            "handlers": handlers_config,
            "loggers": {
                "uvicorn": {
                    "handlers": ["default"],
                    "level": "DEBUG",
                },
                "fastApiBasics": {
                    "handlers": handlers_list,
                    "level": "DEBUG" if isinstance(config, DevConfig) else "INFO",
                    "propagate": False,
                },
                "databases": {
                    "handlers": ["default"],
                    "level": "WARNING",
                },
                "aiosqlite": {
                    "handlers": ["default"],
                    "level": "WARNING",
                },
            },
        }
    )
