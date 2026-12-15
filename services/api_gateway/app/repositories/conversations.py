from fastapi import HTTPException
from sqlalchemy import Select, delete, func, select
from sqlalchemy.orm import selectinload

from ..models.entities import Citation, Conversation, Message, User
from ..schemas.conversations import ChatMessage, Source


def student_conversations(actor: User) -> Select[tuple[Conversation]]:
    if actor.role != "STUDENT":
        raise PermissionError("Historique réservé au compte étudiant.")
    return select(Conversation).where(Conversation.owner_id == actor.user_id)


def owned_conversation(session, actor, conversation_id, *, write=False):
    query = student_conversations(actor).where(Conversation.conversation_id == conversation_id)
    row = session.scalar(query.with_for_update(read=not write))
    if row is None:
        raise HTTPException(404, "Conversation inaccessible.")
    return row


def serialize_message(row):
    sources = []
    for citation in sorted(row.citations, key=lambda c: (c.position is None, c.position, c.citation_id)):
        doc = citation.document
        available = (doc.deleted_at is None and doc.status == "ready" and
                     (doc.visibility == "UNIVERSITY" or doc.owner_id == row.owner_id))
        sources.append(Source(chunk_id=citation.chunk_id, document_id=citation.document_id,
                              page_number=citation.page_number, available=available,
                              filename=doc.filename if available else None,
                              passage=citation.passage if available else None))
    return ChatMessage(message_id=row.message_id, position=row.position, role=row.role,
                       text=row.text, outcome=row.outcome, citations=sources)


def history(session, conversation_id):
    rows = session.scalars(select(Message).where(Message.conversation_id == conversation_id)
                           .options(selectinload(Message.citations).joinedload(Citation.document))
                           .order_by(Message.position))
    return [serialize_message(row) for row in rows]


def append_turn(session, conversation, question, answer, sources, documents):
    last = session.scalar(select(func.max(Message.position)).where(
        Message.conversation_id == conversation.conversation_id)) or 0
    keys = dict(conversation_id=conversation.conversation_id, owner_id=conversation.owner_id,
                course_id=conversation.course_id)
    prompt = Message(**keys, position=last + 1, role="user", text=question)
    response = Message(**keys, position=last + 2, role="assistant", text=answer,
                       outcome="answered" if sources else "no_context")
    for position, passage in enumerate(sources, start=1):
        doc = documents[passage.document_id]
        response.citations.append(Citation(owner_id=conversation.owner_id, document=doc,
                                           course_id=conversation.course_id, position=position,
                                           audience=doc.audience, page_number=passage.page_number,
                                           chunk_id=passage.chunk_id, passage=passage.text))
    session.add_all([prompt, response])
    session.flush()
    return [serialize_message(prompt), serialize_message(response)]


def delete_conversation(session, conversation):
    messages = select(Message.message_id).where(Message.conversation_id == conversation.conversation_id)
    session.execute(delete(Citation).where(Citation.message_id.in_(messages)))
    session.execute(delete(Message).where(Message.conversation_id == conversation.conversation_id))
    session.execute(delete(Conversation).where(Conversation.conversation_id == conversation.conversation_id))
