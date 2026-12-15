from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"


class Settings(BaseSettings):
    model_cache: Path = Path("/var/cache/model")
    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_collection: str = "study_wizard_minilm_v1"
    qdrant_timeout_seconds: int = Field(8, ge=1)
    search_top_k: int = Field(5, ge=1, le=20)
    search_min_score: float = Field(.40, ge=-1, le=1)
