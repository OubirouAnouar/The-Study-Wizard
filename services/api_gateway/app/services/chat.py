import asyncio
import re

from fastapi import HTTPException

from ..clients.generation import generate_peer
from ..models.entities import Document
from ..repositories.conversations import append_turn, owned_conversation
from ..repositories.documents import searchable_documents
from ..schemas.conversations import Turn
from .search import authorized_search

NO_CONTEXT = "Les documents disponibles ne permettent pas de répondre à cette question."


def resolve_sources(result, passages):
    by_id = {p.chunk_id: p for p in passages}
    ids = result.cited_chunk_ids
    labels = re.compile(r"\[([1-9][0-9]*)\]")
    markers = list(dict.fromkeys(labels.findall(result.answer)))
    malformed = re.search(r"[\[\]]", labels.sub("", result.answer))
    if (malformed or len(set(ids)) != len(ids) or not set(ids).issubset(by_id)
            or markers != [str(n) for n in range(1, len(ids) + 1)]):
        raise HTTPException(502, "Citations de génération invalides.")
    return [by_id[key] for key in ids]


def chat_turn(session, actor, conversation_id, body, settings, request_id):
    owned_conversation(session, actor, conversation_id)
    passages = authorized_search(body, actor, session, settings, request_id).passages
    session.commit()  # Libérer les verrous SQL avant l'appel HTTP.
    sources = []
    answer = NO_CONTEXT
    if passages:
        result = asyncio.run(generate_peer(settings, body.question, passages, request_id))
        sources = resolve_sources(result, passages)
        if sources or result.answer == "The available documents do not provide enough information to answer this question.":
            answer = result.answer

    conversation = owned_conversation(session, actor, conversation_id, write=True)
    ids = {p.document_id for p in passages}
    documents = {}
    if ids:
        query = searchable_documents(actor, body.scope).where(Document.document_id.in_(ids))
        documents = {doc.document_id: doc for doc in session.scalars(
            query.order_by(Document.document_id).with_for_update(read=True))}
        if documents.keys() != ids:
            raise HTTPException(404, "Source retirée.")
    messages = append_turn(session, conversation, body.question, answer, sources, documents)
    return Turn(conversation_id=conversation_id, messages=messages)
