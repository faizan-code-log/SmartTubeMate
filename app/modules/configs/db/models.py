"""
Database Models

SQLAlchemy ORM models for the application.
"""

import datetime
from typing import Optional, Dict
from sqlalchemy import ForeignKey, MetaData
from sqlalchemy.dialects.postgresql import VARCHAR, TEXT, INTEGER, DATE, SMALLINT, JSONB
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
    """YouTube channel table."""
    __tablename__ = "channel"
    
    id: Mapped[int] = mapped_column(INTEGER, primary_key=True, nullable=False)
    name: Mapped[str] = mapped_column(VARCHAR(128), nullable=False, unique=True)
    url: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, unique=True)
    profileImg: Mapped[str] = mapped_column(VARCHAR(255), nullable=False, unique=True)
    
    def __init__(self, channelUrl: str, channelName: str, profile: str):
        self.url = channelUrl
        self.name = channelName
        self.profileImg = profile
    
    def __repr__(self) -> str:
        return f"<YtChannel(id={self.id}, name='{self.name}', url='{self.url}')>"


class Chat(Base):
    """Chat sessions table."""
    __tablename__ = "chat"
    
    channelId: Mapped[int] = mapped_column(
        INTEGER,
        ForeignKey(YtChannel.id, ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=True,
        nullable=False
    )
    id: Mapped[int] = mapped_column(
        INTEGER,
        primary_key=True,
        nullable=False
    )
    previewText: Mapped[str] = mapped_column(VARCHAR(64), nullable=False)
    
    def __init__(self, channelId: int, previewText: str):
        self.channelId = channelId
        self.previewText = previewText
    
    def __repr__(self) -> str:
        return f"<Chat(channelId={self.channelId}, id={self.id}, previewText='{self.previewText}')>"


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


class Conversation(Base):
    """Conversation messages table."""
    __tablename__ = "conversation"
    
    channelId: Mapped[int] = mapped_column(
        INTEGER,
        ForeignKey(Chat.channelId, ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=True,
        nullable=False
    )
    chatId: Mapped[int] = mapped_column(
        INTEGER,
        ForeignKey(Chat.id, ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=True,
        nullable=False
    )
    id: Mapped[int] = mapped_column(
        INTEGER,
        primary_key=True,
        nullable=False
    )
    msgtype: Mapped[int] = mapped_column(
        SMALLINT,
        ForeignKey(MsgType.msgtype, ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False
    )
    messageText: Mapped[str] = mapped_column(TEXT, nullable=False)
    response_metadata: Mapped[Optional[Dict]] = mapped_column(JSONB, nullable=True)
    
    def __init__(
        self,
        channelId: int,
        chatId: int,
        msgtype: int,
        messageText: str,
        response_metadata: Optional[Dict] = None,
    ):
        """Initialize Conversation with corrected parameter name."""
        self.channelId = channelId
        self.chatId = chatId
        self.msgtype = msgtype
        self.messageText = messageText
        self.response_metadata = response_metadata
    
    def __repr__(self) -> str:
        return f"<Conversation(channelId={self.channelId}, chatId={self.chatId}, id={self.id})>"

