from uuid import UUID

from pydantic import BaseModel, PositiveInt


class Confirmation(BaseModel):
    document_id: UUID
    chunk_count: PositiveInt
