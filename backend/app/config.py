from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    jwt_secret: str = Field(min_length=32)
    token_minutes: int = 60
    max_upload_bytes: int = 2_000_000
    # Only needed while developing. In production the API serves the web app itself.
    cors_origins: list[str] = ["http://localhost:8081"]
    # Folder with the built web app. Skipped if it doesn't exist.
    web_dir: str = "web"
    auth_requests_per_minute: int = 20


settings = Settings()
