import os
from dataclasses import dataclass


@dataclass
class WebConfig:
    app_name: str = "PROSIM"
    app_version: str = "0.1.0"
    debug: bool = False
    database_url: str = "sqlite:///./data/classes.db"

    @classmethod
    def from_env(cls) -> "WebConfig":
        return cls(
            debug=os.getenv("PROSIM_DEBUG", "").lower() in ("true", "1", "yes"),
            database_url=os.getenv("PROSIM_DATABASE_URL", cls.database_url),
        )


_config: WebConfig | None = None


def get_settings() -> WebConfig:
    global _config
    if _config is None:
        _config = WebConfig.from_env()
    return _config
