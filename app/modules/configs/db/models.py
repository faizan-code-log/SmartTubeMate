"""
Database Models

SQLAlchemy ORM models for the application.
"""

import datetime
from typing import Optional, Dict
from sqlalchemy import ForeignKey, MetaData, func
from sqlalchemy.dialects.postgresql import (
    VARCHAR,
    TEXT,
    INTEGER,
    DATE,
    SMALLINT,
    JSONB,
    BOOLEAN,
    TIMESTAMP,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.config import dbConnection


class Base(DeclarativeBase):
    """Base class for all database models."""
    metadata = MetaData(schema=dbConnection["DB_SCHEMA"])


class Status(Base):
    """Status lookup table."""
    __tablename__ = "status"
    
    status: Mapped[int] = mapped_column(SMALLINT, primary_key=True, nullable=False)
    description: Mapped[str] = mapped_column(VARCHAR(64), nullable=False)
    
    def __init__(self, status: int, description: str):
        self.status = status
        self.description = description
    
    def __repr__(self) -> str:
        return f"<Status(status={self.status}, description='{self.description}')>"


class Ingested(Base):
    """Ingested videos table."""
    __tablename__ = "ingested"
    
    id: Mapped[int] = mapped_column(INTEGER, primary_key=True, nullable=False)
    title: Mapped[str] = mapped_column(VARCHAR(255), nullable=False)
    url: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, unique=True)
    uploadDate: Mapped[datetime.date] = mapped_column(DATE, nullable=False)
    insertDate: Mapped[datetime.date] = mapped_column(DATE, nullable=False)
    status: Mapped[int] = mapped_column(
        SMALLINT,
        ForeignKey(Status.status, ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False
    )
    
    def __init__(self, title: str, url: str, uploadDate: datetime.date, insertDate: datetime.date, status: int):
        self.title = title
        self.url = url
        self.uploadDate = uploadDate
        self.insertDate = insertDate
        self.status = status
    
    def __repr__(self) -> str:
        return f"<Ingested(id={self.id}, title='{self.title[:50]}...', url='{self.url}')>"


class YtChannel(Base):
    """YouTube channel catalog (global scope)."""
    __tablename__ = "channel"
    
    id: Mapped[int] = mapped_column(INTEGER, primary_key=True, nullable=False)
    url: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(VARCHAR(128), nullable=False)
    profileImg: Mapped[Optional[str]] = mapped_column(VARCHAR(255), nullable=True)
    createdAt: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    isActive: Mapped[bool] = mapped_column(
        BOOLEAN,
        nullable=False,
        default=True,
        server_default="true",
    )
    
    def __repr__(self) -> str:
        return f"<YtChannel(id={self.id}, name='{self.name}', url='{self.url}')>"


class Chat(Base):
    """User chat sessions (channel-agnostic)."""
    __tablename__ = "chat"
    
    id: Mapped[int] = mapped_column(INTEGER, primary_key=True, nullable=False)
    title: Mapped[Optional[str]] = mapped_column(VARCHAR(255), nullable=True)
    createdAt: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updatedAt: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    
    def __repr__(self) -> str:
        return f"<Chat(id={self.id}, title='{self.title}')>"


class MsgType(Base):
    """Message type lookup table."""
    __tablename__ = "msgtype"
    
    msgtype: Mapped[int] = mapped_column(SMALLINT, primary_key=True, nullable=False)
    description: Mapped[str] = mapped_column(VARCHAR(64), nullable=False)
    
    def __init__(self, msgtype: int, description: str):
        self.msgtype = msgtype
        self.description = description
    
    def __repr__(self) -> str:
        return f"<MsgType(msgtype={self.msgtype}, description='{self.description}')>"


class Message(Base):
    """Messages table storing user prompts and channel responses."""
    __tablename__ = "message"
    
    id: Mapped[int] = mapped_column(INTEGER, primary_key=True, nullable=False)
    chatId: Mapped[int] = mapped_column(
        INTEGER,
        ForeignKey("chat.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    parentMessageId: Mapped[Optional[int]] = mapped_column(
        INTEGER,
        ForeignKey("message.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=True,
    )
    channelId: Mapped[Optional[int]] = mapped_column(
        INTEGER,
        ForeignKey("channel.id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
    )
    msgtype: Mapped[int] = mapped_column(
        SMALLINT,
        ForeignKey("msgtype.msgtype", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    messageText: Mapped[Optional[str]] = mapped_column(TEXT, nullable=True)
    response_metadata: Mapped[Optional[Dict]] = mapped_column(JSONB, nullable=True)
    createdAt: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    
    def __repr__(self) -> str:
        return f"<Message(id={self.id}, chatId={self.chatId}, parentMessageId={self.parentMessageId}, channelId={self.channelId})>"


class MessageChannel(Base):
    """Mapping of user prompt messages to selected channels."""
    __tablename__ = "message_channel"
    
    messageId: Mapped[int] = mapped_column(
        INTEGER,
        ForeignKey("message.id", ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    channelId: Mapped[int] = mapped_column(
        INTEGER,
        ForeignKey("channel.id", ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    
    def __repr__(self) -> str:
        return f"<MessageChannel(messageId={self.messageId}, channelId={self.channelId})>"

