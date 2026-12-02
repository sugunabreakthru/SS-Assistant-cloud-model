import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import os
from sqlalchemy import (
    Boolean,
    BigInteger,
    Column,
    DateTime,
    ForeignKey,
    String,
    Text,
    desc,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

logger = logging.getLogger(__name__)

POSTGRES_SCHEMA = os.getenv("POSTGRES_SCHEMA", "ssl_ai2")

Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": POSTGRES_SCHEMA}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    external_subject_id = Column(String, nullable=True)
    display_name = Column(String, nullable=False, default="Sakthi Sugars User")
    email = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = {"schema": POSTGRES_SCHEMA}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey(f"{POSTGRES_SCHEMA}.users.id"), nullable=False)
    title = Column(String, nullable=True)
    is_pinned = Column(Boolean, default=False, nullable=False)
    is_archived = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = {"schema": POSTGRES_SCHEMA}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(UUID(as_uuid=True), ForeignKey(f"{POSTGRES_SCHEMA}.conversations.id"), nullable=False)
    role = Column(String, nullable=False)  # 'user' or 'assistant'
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class QueryAudit(Base):
    __tablename__ = "query_audit"
    __table_args__ = {"schema": POSTGRES_SCHEMA}

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    message_id = Column(UUID(as_uuid=True), ForeignKey(f"{POSTGRES_SCHEMA}.messages.id"), nullable=True)
    generated_sql = Column(Text, nullable=True)
    execution_time_ms = Column(BigInteger, nullable=True)
    row_count = Column(BigInteger, nullable=True)
    status = Column(String, nullable=False, default="success")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)



class ChatHistoryService:
    """
    Manages storing and retrieving conversational history in PostgreSQL schema ssl_ai.
    """

    def __init__(self, engine: Engine | None = None):
        self.engine = engine
        self.default_user_id = None
        self._ensure_default_user()

    def _ensure_default_user(self):
        if self.engine is None:
            return
        try:
            Session = sessionmaker(bind=self.engine)
            with Session() as session:
                user = session.query(User).first()
                if user:
                    self.default_user_id = user.id
                else:
                    new_user = User(
                        id=uuid.uuid4(),
                        external_subject_id="dev-default-user",
                        display_name="Dev User (dev-default-user)",
                        email="dev-default-user@sakthisugars.local",
                    )
                    session.add(new_user)
                    session.commit()
                    self.default_user_id = new_user.id
                logger.info(f"Using default PostgreSQL user ID: {self.default_user_id}")
        except Exception as exc:
            logger.error(f"Error ensuring default user in ssl_ai.users: {exc}")

    def _to_uuid(self, val: str | uuid.UUID | None) -> uuid.UUID:
        if isinstance(val, uuid.UUID):
            return val
        if not val:
            return uuid.uuid4()
        try:
            return uuid.UUID(str(val))
        except ValueError:
            # Deterministic namespace UUID for non-standard IDs like "123" or "conv_abc"
            return uuid.uuid5(uuid.NAMESPACE_DNS, str(val))

    def get_or_create_conversation(
        self,
        conversation_id: str | None = None,
        title: str | None = None,
    ) -> uuid.UUID:
        """
        Ensure conversation exists in ssl_ai.conversations, returning its UUID.
        """
        conv_uuid = self._to_uuid(conversation_id)
        if self.engine is None:
            return conv_uuid

        try:
            Session = sessionmaker(bind=self.engine)
            with Session() as session:
                conv = session.query(Conversation).filter(Conversation.id == conv_uuid).first()
                if not conv:
                    if not self.default_user_id:
                        self._ensure_default_user()
                    conv = Conversation(
                        id=conv_uuid,
                        user_id=self.default_user_id,
                        title=title[:250] if title else "Sakthi Sugars Chat",
                        is_pinned=False,
                        is_archived=False,
                        created_at=datetime.now(timezone.utc),
                        updated_at=datetime.now(timezone.utc),
                    )
                    session.add(conv)
                    session.commit()
                return conv.id
        except Exception as exc:
            logger.error(f"Error ensuring conversation {conv_uuid}: {exc}")
            return conv_uuid

    def save_interaction(
        self,
        conversation_id: str,
        user_message: str,
        assistant_response: str,
        intent: str | None = None,
        generated_sql: str | None = None,
        validation_status: str | None = None,
        execution_status: str | None = None,
        query_result: Any | None = None,
        row_count: int | None = None,
        response_time_ms: int | None = None,
        error_message: str | None = None,
    ) -> bool:
        """
        Save user message, assistant response, and query audit log to PostgreSQL.
        """
        if self.engine is None:
            logger.warning("No PostgreSQL engine configured for chat history.")
            return False

        try:
            conv_uuid = self.get_or_create_conversation(conversation_id, title=user_message[:50])
            Session = sessionmaker(bind=self.engine)
            with Session() as session:
                # 1. User message
                user_msg = Message(
                    id=uuid.uuid4(),
                    conversation_id=conv_uuid,
                    role="user",
                    content=user_message,
                    created_at=datetime.now(timezone.utc),
                )
                session.add(user_msg)

                # 2. Assistant message
                asst_msg_id = uuid.uuid4()
                asst_msg = Message(
                    id=asst_msg_id,
                    conversation_id=conv_uuid,
                    role="assistant",
                    content=assistant_response,
                    created_at=datetime.now(timezone.utc),
                )
                session.add(asst_msg)

                # 3. Query audit if SQL was generated or attempted
                if generated_sql:
                    allowed_audit_statuses = {"generated", "executed", "success", "failed", "rejected"}
                    clean_status = (execution_status or "success").lower()
                    if clean_status not in allowed_audit_statuses:
                        if clean_status in {"valid", "ok"}:
                            clean_status = "success"
                        elif clean_status in {"blocked", "invalid"}:
                            clean_status = "rejected"
                        else:
                            clean_status = "failed"

                    audit = QueryAudit(
                        id=uuid.uuid4(),
                        message_id=asst_msg_id,
                        generated_sql=generated_sql,
                        execution_time_ms=response_time_ms,
                        row_count=row_count,
                        status=clean_status,
                        created_at=datetime.now(timezone.utc),
                    )
                    session.add(audit)


                # Update conversation timestamp
                conv = session.query(Conversation).filter(Conversation.id == conv_uuid).first()
                if conv:
                    conv.updated_at = datetime.now(timezone.utc)

                session.commit()
                return True
        except Exception as exc:
            logger.error(f"Error saving chat interaction to PostgreSQL: {exc}")
            return False

    def get_recent_context(
        self,
        conversation_id: str,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """
        Retrieve recent conversation turns for context understanding.
        """
        if self.engine is None or not conversation_id:
            return []

        try:
            conv_uuid = self._to_uuid(conversation_id)
            Session = sessionmaker(bind=self.engine)
            with Session() as session:
                records = (
                    session.query(Message)
                    .filter(Message.conversation_id == conv_uuid)
                    .order_by(desc(Message.created_at))
                    .limit(limit * 2)
                    .all()
                )

                records.reverse()
                return [
                    {
                        "role": r.role,
                        "content": r.content,
                        "created_at": r.created_at.isoformat() if r.created_at else None,
                    }
                    for r in records
                ]
        except Exception as exc:
            logger.error(f"Error retrieving recent context from PostgreSQL: {exc}")
            return []

    def get_conversations(self, limit: int = 100) -> list[dict[str, Any]]:
        """
        Retrieve recent conversations ordered by updated_at descending.
        Only returns conversations that have at least one message.
        """
        if self.engine is None:
            return []

        try:
            Session = sessionmaker(bind=self.engine)
            with Session() as session:
                # Get conversations with their latest message time
                convs = (
                    session.query(Conversation)
                    .filter(Conversation.is_archived == False)
                    .order_by(desc(Conversation.updated_at))
                    .limit(limit)
                    .all()
                )
                results = []
                for c in convs:
                    results.append({
                        "id": str(c.id),
                        "title": c.title or "Sakthi Sugars Chat",
                        "created_at": c.created_at.isoformat() if c.created_at else None,
                        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
                    })
                return results
        except Exception as exc:
            logger.error(f"Error retrieving conversations: {exc}")
            return []

    def get_conversation_history(
        self,
        conversation_id: str,
    ) -> list[dict[str, Any]]:
        """
        Retrieve all messages for a given conversation with SQL audit metadata.
        """
        if self.engine is None or not conversation_id:
            return []

        try:
            conv_uuid = self._to_uuid(conversation_id)
            Session = sessionmaker(bind=self.engine)
            with Session() as session:
                records = (
                    session.query(Message)
                    .filter(Message.conversation_id == conv_uuid)
                    .order_by(Message.created_at.asc())
                    .all()
                )
                if not records:
                    return []

                # Fetch audits for assistant messages
                msg_ids = [r.id for r in records if r.role == "assistant"]
                audits = {}
                if msg_ids:
                    audit_records = (
                        session.query(QueryAudit)
                        .filter(QueryAudit.message_id.in_(msg_ids))
                        .all()
                    )
                    for a in audit_records:
                        audits[a.message_id] = a

                results = []
                last_user_q = ""
                for r in records:
                    if r.role == "user":
                        last_user_q = r.content
                        results.append({
                            "id": str(r.id),
                            "conversation_id": str(r.conversation_id),
                            "role": "user",
                            "content": r.content,
                            "timestamp": r.created_at.isoformat() if r.created_at else None,
                        })
                    else:
                        audit = audits.get(r.id)
                        results.append({
                            "id": str(r.id),
                            "conversation_id": str(r.conversation_id),
                            "role": "assistant",
                            "question": last_user_q,
                            "content": r.content,
                            "sql": audit.generated_sql if audit else None,
                            "rowCount": audit.row_count if audit else None,
                            "responseTimeMs": audit.execution_time_ms if audit else None,
                            "timestamp": r.created_at.isoformat() if r.created_at else None,
                        })
                return results
        except Exception as exc:
            logger.error(f"Error retrieving conversation history: {exc}")
            return []

    def delete_conversation(self, conversation_id: str) -> bool:
        """
        Delete a conversation and its messages and audit records.
        """
        if self.engine is None or not conversation_id:
            return False
        try:
            conv_uuid = self._to_uuid(conversation_id)
            Session = sessionmaker(bind=self.engine)
            with Session() as session:
                msgs = session.query(Message).filter(Message.conversation_id == conv_uuid).all()
                msg_ids = [m.id for m in msgs]
                if msg_ids:
                    session.query(QueryAudit).filter(QueryAudit.message_id.in_(msg_ids)).delete(synchronize_session=False)
                    session.query(Message).filter(Message.conversation_id == conv_uuid).delete(synchronize_session=False)
                session.query(Conversation).filter(Conversation.id == conv_uuid).delete(synchronize_session=False)
                session.commit()
                return True
        except Exception as exc:
            logger.error(f"Error deleting conversation {conversation_id}: {exc}")
            return False

    def rename_conversation(self, conversation_id: str, new_title: str) -> bool:
        """
        Rename a conversation in PostgreSQL.
        """
        if self.engine is None or not conversation_id or not new_title:
            return False
        try:
            conv_uuid = self._to_uuid(conversation_id)
            Session = sessionmaker(bind=self.engine)
            with Session() as session:
                conv = session.query(Conversation).filter(Conversation.id == conv_uuid).first()
                if conv:
                    conv.title = new_title[:250]
                    conv.updated_at = datetime.now(timezone.utc)
                    session.commit()
                    return True
                return False
        except Exception as exc:
            logger.error(f"Error renaming conversation {conversation_id}: {exc}")
            return False

    def get_conversation_queries(
        self,
        conversation_id: str,
    ) -> list[dict[str, Any]]:
        """
        Retrieve all assistant messages and associated query audit records for a conversation.
        Used to reconstruct chartable data on demand.
        """
        if self.engine is None or not conversation_id:
            return []

        try:
            conv_uuid = self._to_uuid(conversation_id)
            Session = sessionmaker(bind=self.engine)
            with Session() as session:
                messages = (
                    session.query(Message)
                    .filter(Message.conversation_id == conv_uuid)
                    .order_by(Message.created_at.asc())
                    .all()
                )

                results = []
                last_user_q = ""
                for msg in messages:
                    if msg.role == "user":
                        last_user_q = msg.content
                    elif msg.role == "assistant":
                        audit = (
                            session.query(QueryAudit)
                            .filter(QueryAudit.message_id == msg.id)
                            .first()
                        )
                        if audit and audit.generated_sql:
                            results.append({
                                "message_id": str(msg.id),
                                "question": last_user_q or "Sakthi Sugars Business Intelligence",
                                "content": msg.content,
                                "sql": audit.generated_sql,
                                "row_count": audit.row_count,
                                "created_at": msg.created_at.isoformat() if msg.created_at else None,
                            })
                return results
        except Exception as exc:
            logger.error(f"Error retrieving conversation queries: {exc}")
            return []

