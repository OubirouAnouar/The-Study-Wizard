from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, PositiveInt, StringConstraints, field_validator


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
    page_number: PositiveInt
    text: str = Field(min_length=1)
    score: FiniteFloat


class SearchResult(BaseModel):
    passages: list[Passage]
