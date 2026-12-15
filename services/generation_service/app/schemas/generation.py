from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StringConstraints, field_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Passage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chunk_id: UUID
    document_id: UUID
    page_number: int = Field(strict=True, ge=1)
    text: Text = Field(max_length=8000)
    score: FiniteFloat


class GenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Text = Field(max_length=4000)
    passages: list[Passage] = Field(max_length=20)

    @field_validator("passages")
    @classmethod
    def unique_ids(cls, passages):
        if len({p.chunk_id for p in passages}) != len(passages):
            raise ValueError("Passage dupliqué.")
        return passages


class GenerationResult(BaseModel):
    answer: str
    cited_chunk_ids: list[UUID]
