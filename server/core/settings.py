from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        case_sensitive=True, env_file=(ROOT_DIR / ".env", ROOT_DIR / ".env.local"), extra="ignore"
    )
    api_key: str = Field(alias="LIVEKIT_API_KEY")
    api_secret: str = Field(alias="LIVEKIT_API_SECRET")
    server_url: str = Field(alias="LIVEKIT_URL")
    # Comma-separated list of allowed browser origins, e.g. https://app.example.com
    cors_origins: str = Field(default="", alias="CORS_ORIGINS")


settings = Settings()
