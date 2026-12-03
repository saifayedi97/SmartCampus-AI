from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "SmartCampus AI API"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "postgresql+psycopg://smartcampus:smartcampus_dev@localhost:5432/smartcampus"
    secret_key: str = "change-me-in-production"
    cors_origins: str = "http://localhost:5173"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
