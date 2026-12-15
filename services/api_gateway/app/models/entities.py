from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint, Computed, DateTime, ForeignKey, ForeignKeyConstraint, MetaData,
    UniqueConstraint, func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={
        "pk": "pk_%(table_name)s", "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
    })


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(),
    )


class User(Timestamps, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("user_id", "role"),
        CheckConstraint("role IN ('ADMIN','STUDENT')", name="account_role"),
        CheckConstraint("email <> '' AND email = lower(trim(email))", name="normalized_email"),
    )
    user_id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str | None]
    role: Mapped[str] = mapped_column(server_default="STUDENT")
    password_hash: Mapped[str]
    courses: Mapped[list[Course]] = relationship(back_populates="owner")


class Course(Timestamps, Base):
    __tablename__ = "courses"
    __table_args__ = (UniqueConstraint("course_id", "user_id"),)
    course_id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.user_id"), index=True)
    name: Mapped[str]
    owner: Mapped[User] = relationship(back_populates="courses")
    documents: Mapped[list[Document]] = relationship(back_populates="course")
    conversations: Mapped[list[Conversation]] = relationship(back_populates="course")


class Document(Timestamps, Base):
    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("document_id", "course_id"),
        UniqueConstraint("document_id", "audience"),
        ForeignKeyConstraint(["course_id", "owner_id"], ["courses.course_id", "courses.user_id"]),
        ForeignKeyConstraint(["owner_id", "uploader_role"], ["users.user_id", "users.role"]),
        CheckConstraint("visibility IN ('UNIVERSITY','PERSONAL') AND "
                        "(visibility = 'PERSONAL' OR course_id IS NULL)", name="visibility"),
        CheckConstraint(
            "(status = 'ready' AND chunk_count > 0 AND error_code IS NULL) OR "
            "(status = 'indexing' AND chunk_count = 0 AND error_code IS NULL) OR "
            "(status = 'failed' AND chunk_count = 0)", name="index_state",
        ),
    )
    document_id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    course_id: Mapped[UUID | None] = mapped_column(index=True)
    owner_id: Mapped[UUID] = mapped_column(index=True)
    visibility: Mapped[str] = mapped_column(server_default="PERSONAL")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    uploader_role: Mapped[str] = mapped_column(Computed(
        "CASE WHEN visibility = 'UNIVERSITY' THEN 'ADMIN' ELSE 'STUDENT' END"))
    audience: Mapped[str] = mapped_column(Computed(
        "CASE WHEN visibility = 'UNIVERSITY' THEN 'UNIVERSITY' ELSE owner_id::text END"))
    filename: Mapped[str]
    storage_key: Mapped[str] = mapped_column(unique=True)
    status: Mapped[str] = mapped_column(server_default="indexing")
    chunk_count: Mapped[int] = mapped_column(server_default="0")
    error_code: Mapped[str | None]
    course: Mapped[Course | None] = relationship(back_populates="documents")


class Conversation(Timestamps, Base):
    __tablename__ = "conversations"
    __table_args__ = (
        UniqueConstraint("conversation_id", "course_id"),
        UniqueConstraint("conversation_id", "owner_id"),
        ForeignKeyConstraint(["course_id", "owner_id"], ["courses.course_id", "courses.user_id"]),
    )
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.user_id"), index=True)
    conversation_id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    course_id: Mapped[UUID | None] = mapped_column(index=True)
    title: Mapped[str]
    course: Mapped[Course | None] = relationship(back_populates="conversations")
    messages: Mapped[list[Message]] = relationship(back_populates="conversation", order_by="Message.position")


class Message(Timestamps, Base):
    __tablename__ = "messages"
    __table_args__ = (
        ForeignKeyConstraint(["conversation_id", "owner_id"],
                             ["conversations.conversation_id", "conversations.owner_id"]),
        UniqueConstraint("conversation_id", "position"),
        UniqueConstraint("message_id", "owner_id", "outcome"),
        CheckConstraint("position >= 1", name="positive_position"),
        CheckConstraint(
            "(role = 'user' AND outcome IS NULL) OR "
            "(role = 'assistant' AND outcome IS NOT NULL AND outcome IN ('answered','no_context'))",
            name="role_outcome",
        ),
    )
    message_id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID]
    course_id: Mapped[UUID | None]  # Valeur historique de 0001.
    owner_id: Mapped[UUID]
    position: Mapped[int]
    role: Mapped[str]
    text: Mapped[str]
    outcome: Mapped[str | None]
    conversation: Mapped[Conversation] = relationship(back_populates="messages")
    citations: Mapped[list[Citation]] = relationship(back_populates="message")


class Citation(Base):
    __tablename__ = "citations"
    __table_args__ = (
        ForeignKeyConstraint(["message_id", "owner_id", "outcome"],
                             ["messages.message_id", "messages.owner_id", "messages.outcome"]),
        ForeignKeyConstraint(["document_id", "audience"], ["documents.document_id", "documents.audience"]),
        CheckConstraint("audience = 'UNIVERSITY' OR audience = owner_id::text", name="permitted_audience"),
        UniqueConstraint("message_id", "chunk_id"),
        UniqueConstraint("message_id", "position"),
        CheckConstraint("position >= 1", name="positive_citation_position"),
        CheckConstraint("page_number >= 1", name="positive_page"),
        CheckConstraint("outcome = 'answered'", name="answered_only"),
    )
    audience: Mapped[str]
    position: Mapped[int | None]
    passage: Mapped[str | None]
    citation_id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    message_id: Mapped[UUID]
    course_id: Mapped[UUID | None]  # Valeur historique de 0001.
    owner_id: Mapped[UUID]
    outcome: Mapped[str] = mapped_column(server_default="answered")
    document_id: Mapped[UUID] = mapped_column(index=True)
    chunk_id: Mapped[UUID]
    page_number: Mapped[int]
    message: Mapped[Message] = relationship(back_populates="citations")
    document: Mapped[Document] = relationship()
