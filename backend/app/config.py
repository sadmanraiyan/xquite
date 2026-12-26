from pydantic import Field, field_validator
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
    # For the copy anyone can open. Turns off sign ups, so nobody keeps real
    # bank data on a server that isn't ready for it.
    public_demo: bool = False

    @field_validator("database_url")
    @classmethod
    def use_our_driver(cls, url: str) -> str:
        """Hosts hand out postgres:// links. SQLAlchemy needs the driver named."""
        scheme, _, rest = url.strip().partition("://")
        return f"postgresql+psycopg://{rest}" if scheme in ("postgres", "postgresql") else url


settings = Settings()
