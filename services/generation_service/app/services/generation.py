from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, ValidationError

from ..core.errors import GenerationError, invalid_output
from ..prompts.rag import messages
from ..schemas.generation import GenerationResult, Text

INSUFFICIENT = {"fr": "Les documents disponibles ne permettent pas de répondre à cette question.",
                "en": "The available documents do not provide enough information to answer this question."}


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Text = Field(pattern=r"^[^\[\]]+$")
    sources: list[Annotated[StrictInt, Field(ge=1, le=20)]] = Field(min_length=1, max_length=20)


class Completion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language: Literal["en", "fr"]
    claims: list[Claim]


async def generate(body, provider):
    if not body.passages:
        raise GenerationError(422, "EMPTY_CONTEXT", INSUFFICIENT["fr"])
    content = await provider.complete(messages(body))
    try:
        result = Completion.model_validate_json(content)
    except ValidationError:
        raise invalid_output() from None
    if not result.claims:
        return GenerationResult(answer=INSUFFICIENT[result.language], cited_chunk_ids=[])
    lines = []
    citations = {}
    for claim in result.claims:
        labels = []
        for ref in dict.fromkeys(claim.sources):
            if ref > len(body.passages):
                raise invalid_output()
            chunk_id = body.passages[ref - 1].chunk_id
            # Les labels publics indexent la liste dédupliquée, dans l'ordre de première citation.
            label = citations.setdefault(chunk_id, len(citations) + 1)
            labels.append(f"[{label}]")
        lines.append(claim.text + " " + " ".join(labels))
    return GenerationResult(answer=" ".join(lines), cited_chunk_ids=list(citations))
