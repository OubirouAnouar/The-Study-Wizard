from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class ConversationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class ConversationInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    conversation_id: UUID
    title: str
    created_at: datetime


class ConversationList(BaseModel):
    items: list[ConversationInfo]


class Source(BaseModel):
    chunk_id: UUID
    document_id: UUID
    page_number: int
    available: bool
    filename: str | None
    passage: str | None


class ChatMessage(BaseModel):
    message_id: UUID
    position: int
    role: Literal["user", "assistant"]
    text: str
    outcome: Literal["answered", "no_context"] | None
    citations: list[Source]


class History(BaseModel):
    items: list[ChatMessage]


class Turn(BaseModel):
    conversation_id: UUID
    messages: list[ChatMessage]


class GenerationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    cited_chunk_ids: list[UUID] = Field(max_length=20)
