from pathlib import Path

from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[4] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_gateway_url: HttpUrl = HttpUrl("http://localhost:8000")
    gateway_bind_host: str = "127.0.0.1"
    database_url: SecretStr | None = None
    jwt_secret: SecretStr | None = None
    jwt_ttl_minutes: int = Field(default=30, ge=1, le=1440)
    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = "the_study_wizard"
    postgres_user: str = "study_wizard"
    postgres_password: SecretStr | None = None
    ingestion_service_url: HttpUrl = HttpUrl("http://localhost:8001")
    retrieval_service_url: HttpUrl = HttpUrl("http://localhost:8002")
    retrieval_timeout_seconds: float = Field(default=60, gt=0, allow_inf_nan=False)
    generation_service_url: HttpUrl = HttpUrl("http://localhost:8003")
    generation_timeout_seconds: float = Field(default=45, gt=0, allow_inf_nan=False)
    health_timeout_seconds: float = Field(default=3, gt=0, allow_inf_nan=False)
    upload_dir: Path = Path(__file__).resolve().parents[4] / "data" / "uploads"
    pdf_max_bytes: int = Field(default=20 * 1024 * 1024, gt=0)
    ingestion_timeout_seconds: float = Field(default=120, gt=0, allow_inf_nan=False)
    cors_origins: list[str] = ["http://localhost:8080", "http://localhost:5173"]

    @property
    def remote_services(self) -> dict[str, HttpUrl]:
        return {
            "Ingestion Service": self.ingestion_service_url,
            "Retrieval Service": self.retrieval_service_url,
            "Generation Service": self.generation_service_url,
        }
