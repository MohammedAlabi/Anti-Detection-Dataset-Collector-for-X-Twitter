"""
Configuration Manager module using Pydantic BaseSettings.
"""
from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings schema loading from config/settings.env or environment variables."""

    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    STORAGE_STATE_PATH: Path = Field(default=Path("storage_state.json"))
    DATA_DIR: Path = Field(default=Path("data"))
    MEDIA_DIR: Path = Field(default=Path("media"))
    LOGS_DIR: Path = Field(default=Path("logs"))

    HEADLESS: bool = Field(default=True)
    MIN_DELAY: float = Field(default=2.0)
    MAX_DELAY: float = Field(default=5.0)
    PAGE_TIMEOUT: float = Field(default=60000.0)

    CHECKPOINT_INTERVAL: int = Field(default=20)
    MAX_RETRIES: int = Field(default=3)

    class Config:
        env_file = "config/settings.env"
        env_file_encoding = "utf-8"
        extra = "ignore"


def load_user_config() -> dict:
    """Reads user preferences from config.json if present."""
    config_file = Path("config.json")
    if config_file.exists():
        try:
            import json
            with open(config_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


settings = Settings()
