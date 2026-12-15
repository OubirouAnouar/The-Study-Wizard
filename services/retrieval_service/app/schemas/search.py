from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, PositiveInt, StringConstraints, field_validator

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Question
    requester_id: UUID
    scope: Literal["UNIVERSITY", "PERSONAL"]
    document_ids: list[UUID] = Field(min_length=1)

    @field_validator("document_ids")
    @classmethod
    def unique(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("Identifiants dupliqués")
        return value


class Passage(BaseModel):
    chunk_id: UUID
    document_id: UUID
    page_number: PositiveInt
    text: str = Field(min_length=1)
    score: FiniteFloat


class SearchResult(BaseModel):
    passages: list[Passage]
