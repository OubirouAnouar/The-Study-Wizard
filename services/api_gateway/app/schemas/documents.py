from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DocumentInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    document_id: UUID
    visibility: Literal["PERSONAL", "UNIVERSITY"]
    filename: str
    status: Literal["indexing", "ready", "failed"]
    chunk_count: int
    error_code: str | None


class DocumentList(BaseModel):
    items: list[DocumentInfo]
