from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
DIMENSION = 384
MAX_SEQUENCE = 128
SERVICE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=SERVICE_DIR.parents[1] / ".env", extra="ignore")

    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_collection: str = "study_wizard_minilm_v1"
    qdrant_timeout_seconds: int = Field(15, gt=0)
    model_cache: Path = SERVICE_DIR / "model_cache"
    ingestion_state_dir: Path = SERVICE_DIR / ".state"
    chunk_tokens: int = Field(96, ge=4, le=126)
    chunk_overlap: int = Field(16, ge=0)
    embedding_batch_size: int = Field(16, gt=0, le=128)
    pdf_max_bytes: int = Field(20 * 1024 * 1024, gt=0)

    @model_validator(mode="after")
    def valid_overlap(self):
        if self.chunk_overlap >= self.chunk_tokens:
            raise ValueError("Le chevauchement doit être inférieur à la taille du passage.")
        return self
