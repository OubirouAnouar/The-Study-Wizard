from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from ..core.config import Settings
from ..core.security import auth_settings, db_session, require_role
from ..models.entities import Conversation, User
from ..repositories.conversations import delete_conversation, history, owned_conversation, student_conversations
from ..schemas.conversations import ConversationCreate, ConversationInfo, ConversationList, History, Turn
from ..schemas.search import SearchRequest
from ..services.chat import chat_turn

router = APIRouter(prefix="/api/v1/conversations", tags=["Conversations"])
Student = Annotated[User, Depends(require_role("STUDENT"))]
Database = Annotated[Session, Depends(db_session, scope="function")]


@router.post("", status_code=201, response_model=ConversationInfo)
def create(body: ConversationCreate, actor: Student, session: Database):
    row = Conversation(owner_id=actor.user_id, title=body.title)
    session.add(row)
    session.flush()
    return row


@router.get("", response_model=ConversationList)
def list_conversations(actor: Student, session: Database):
    query = student_conversations(actor).order_by(Conversation.created_at.desc(), Conversation.conversation_id)
    return {"items": session.scalars(query).all()}


@router.get("/{conversation_id}", response_model=ConversationInfo)
def detail(conversation_id: UUID, actor: Student, session: Database):
    return owned_conversation(session, actor, conversation_id)


@router.get("/{conversation_id}/messages", response_model=History)
def messages(conversation_id: UUID, actor: Student, session: Database):
    owned_conversation(session, actor, conversation_id)
    return {"items": history(session, conversation_id)}


@router.post("/{conversation_id}/messages", status_code=201, response_model=Turn)
def send(conversation_id: UUID, body: SearchRequest, request: Request, actor: Student,
         session: Database, settings: Annotated[Settings, Depends(auth_settings)]):
    return chat_turn(session, actor, conversation_id, body, settings, request.state.request_id)


@router.delete("/{conversation_id}", status_code=204)
def remove(conversation_id: UUID, actor: Student, session: Database):
    delete_conversation(session, owned_conversation(session, actor, conversation_id, write=True))
    return Response(status_code=204)
