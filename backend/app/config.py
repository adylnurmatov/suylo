from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Süylö API"
    environment: str = "dev"
    database_url: str = "postgresql+psycopg://suylo:suylo@db:5432/suylo"

    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7

    cors_origins: str = "http://localhost:5173,http://localhost"

    # storage
    storage_backend: str = "local"  # local | s3
    data_dir: str = "data"
    s3_endpoint_url: str | None = None
    s3_bucket: str = "suylo"
    s3_access_key: str | None = None
    s3_secret_key: str | None = None

    # models
    load_models_on_startup: bool = True
    pron_backend: str = "hf"  # hf | mock
    pron_model_id: str = "aismlv/wav2vec2-large-xlsr-kyrgyz"
    calibration_path: str | None = "models/calibration.json"
    gec_model_path: str | None = None
    gec_wordlist: str | None = None

    # limits
    rate_limit_per_minute: int = 60
    max_audio_bytes: int = 5 * 1024 * 1024

    # bootstrap admin
    admin_email: str | None = None
    admin_password: str | None = None
    seed_demo_content: bool = True

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
