from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StringConstraints, field_validator


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    scope: Literal["PERSONAL", "UNIVERSITY"]
    document_ids: list[UUID] | None = Field(default=None, min_length=1)

    @field_validator("document_ids")
    @classmethod
    def valid_selection(cls, value):
        if value is None or len(set(value)) != len(value):
            raise ValueError("Sélection invalide.")
        return value


class Passage(BaseModel):
    chunk_id: UUID
    document_id: UUID
    page_number: int = Field(strict=True, ge=1)
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
    score: FiniteFloat


class SearchResult(BaseModel):
    passages: list[Passage] = Field(max_length=20)

    @field_validator("passages")
    @classmethod
    def distinct_chunks(cls, value):
        if len({p.chunk_id for p in value}) != len(value):
            raise ValueError("Identifiant de passage dupliqué.")
        return value
