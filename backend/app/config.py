from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.paths import DATABASE_FILE, ENV_FILE


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_path: Path = DATABASE_FILE
    brapi_token: str = ""


settings = Settings()
