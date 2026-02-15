

"""
Database Operations

All database CRUD operations with proper error handling and transaction management.
"""

import datetime
from app.modules.configs.logging_config import get_logger
from typing import List, Dict, Optional, Sequence
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.modules.configs.db.models import (
    Status,
    Ingested,
    YtChannel,
    Chat,
    MsgType,
    Message,
    MessageChannel,
)

logger = get_logger(__name__)



# ==================== SERIALIZATION HELPERS ====================

def _serialize_chat(chat: Chat) -> Dict:
    return {
        "id": chat.id,
        "title": chat.title,
        "createdAt": _to_iso_datetime(chat.createdAt),
        "updatedAt": _to_iso_datetime(chat.updatedAt),
    }


def _serialize_message(msg: Message) -> Dict:
    metadata = None
    if msg.response_metadata and isinstance(msg.response_metadata, dict):
        metadata = msg.response_metadata
    return {
        "id": msg.id,
        "msgType": msg.msgtype,
        "msgText": msg.messageText,
        "channelId": msg.channelId,
        "parentMessageId": msg.parentMessageId,
        "metadata": metadata,
        "createdAt": _to_iso_datetime(msg.createdAt),
    }


def _serialize_orphan_parent(parent_id: int, created_at: datetime.datetime) -> Dict:
    return {
        "id": parent_id,
        "msgType": 1,
        "msgText": "",
        "channelId": None,
        "parentMessageId": None,
        "metadata": None,
        "createdAt": _to_iso_datetime(created_at),
        "responses": [],
    }


def _to_iso_datetime(value: Optional[datetime.datetime]) -> Optional[str]:
    if value is None:
        return None
    try:
        return value.isoformat()
    except Exception:
        return value.strftime("%Y-%m-%dT%H:%M:%S")


# ==================== INGESTED OPERATIONS ====================

def add_ingested(
    session: Session,
    title: str,
    url: str,
    upload_date: datetime.date,
    insert_date: datetime.date,
    status: int,
) -> int:
    """
    Add a new ingested video record.
    
    Args:
        session: Database session
        title: Video title
        url: Video URL
        upload_date: Video upload date
        insert_date: Record insertion date
        status: Status code
    
    Returns:
        ID of the created record
    
    Raises:
        IntegrityError: If URL already exists
        SQLAlchemyError: For other database errors
    """
    try:
        # Clean title
        cleaned_title = title.replace(" |", " ")
        
        ingested = Ingested(
            title=cleaned_title,
            url=url,
            uploadDate=upload_date,
            insertDate=insert_date,
            status=status
        )
        
        session.add(ingested)
        session.flush()
        session.refresh(ingested)
        session.commit()
        
        logger.info(f"Added ingested video: {url} (ID: {ingested.id})")
        return ingested.id
        
    except IntegrityError as e:
        session.rollback()
        logger.warning(f"Video already exists: {url}")
        raise IntegrityError(f"Video with URL '{url}' already exists", params=None, orig=e) from e
    except SQLAlchemyError as e:
        session.rollback()
        logger.error(f"Error adding ingested video {url}: {str(e)}")
        raise


def get_video_status(session: Session, url: str) -> Optional[int]:
    """
    Get the current status of a video by URL.
    
    Args:
        session: Database session
        url: Video URL
    
    Returns:
        Status code if found, None otherwise
    """
    try:
        ingested_obj = session.query(Ingested).filter_by(url=url).first()
        return ingested_obj.status if ingested_obj else None
    except SQLAlchemyError as e:
        logger.error(f"Error getting status for video {url}: {str(e)}")
        raise


def update_ingested_status(session: Session, url: str, status: int) -> bool:
    """
    Update the status of an ingested video.
    
    Args:
        session: Database session
        url: Video URL
        status: New status code
    
    Returns:
        True if updated, False if video not found
    """
    try:
        ingested_obj = session.query(Ingested).filter_by(url=url).first()
        if ingested_obj:
            ingested_obj.status = status
            session.flush()
            session.commit()
            logger.info(f"Updated status for video {url} to {status}")
            return True
        else:
            logger.warning(f"Video not found: {url}")
            return False
    except SQLAlchemyError as e:
        session.rollback()
        logger.error(f"Error updating status for video {url}: {str(e)}")
        raise


def video_exists(session: Session, url: str) -> bool:
    """
    Check if a video exists in the database.
    
    Args:
        session: Database session
        url: Video URL
    
    Returns:
        True if video exists, False otherwise
    """
    try:
        return session.query(Ingested).filter_by(url=url).first() is not None
    except SQLAlchemyError as e:
        logger.error(f"Error checking video existence {url}: {str(e)}")
        raise


def get_title_by_url(session: Session, url: str) -> Optional[str]:
    """
    Get video title by URL.
    
    Args:
        session: Database session
        url: Video URL
    
    Returns:
        Video title if found, None otherwise
    """
    try:
        result = session.execute(select(Ingested.title).where(Ingested.url == url))
        return result.scalar_one_or_none()
    except SQLAlchemyError as e:
        logger.error(f"Error retrieving title for video {url}: {str(e)}")
        raise


def get_publish_date(session: Session, url: str) -> Optional[datetime.date]:
    """
    Get video upload date by URL.
    
    Args:
        session: Database session
        url: Video URL
    
    Returns:
        Upload date if found, None otherwise
    """
    try:
        result = session.execute(select(Ingested.uploadDate).where(Ingested.url == url))
        return result.scalar_one_or_none()
    except SQLAlchemyError as e:
        logger.error(f"Error retrieving upload date for video {url}: {str(e)}")
        raise


# ==================== CHANNEL OPERATIONS ====================

def add_new_channel(
    session: Session,
    url: str,
    channel_name: str,
    channel_profile_url: Optional[str] = None,
) -> Optional[int]:
    """
    Add a new YouTube channel.
    
    Args:
        session: Database session
        url: Channel URL
        channel_name: Channel name
        channel_profile_url: Channel profile image URL
    
    Returns:
        Channel ID if created, None if already exists
    """
    try:
        yt_channel = YtChannel(
            url=url,
            name=channel_name,
            profileImg=channel_profile_url,
        )
        
        session.add(yt_channel)
        session.flush()
        session.refresh(yt_channel)
        session.commit()
        
        logger.info(f"Added new channel: {channel_name} (ID: {yt_channel.id})")
        return yt_channel.id
        
    except IntegrityError as e:
        session.rollback()
        logger.warning(f"Channel already exists: {url} - {str(e)}")
        # Try to get existing channel ID
        existing = session.query(YtChannel).filter_by(url=url).first()
        return existing.id if existing else None
    except SQLAlchemyError as e:
        session.rollback()
        logger.error(f"Error adding channel {url}: {str(e)}")
        raise


def get_channels(session: Session) -> List[Dict]:
    """
    Get all channels.
    
    Args:
        session: Database session
    
    Returns:
        List of channel dictionaries
    """
    try:
        result = session.query(YtChannel).all()
        return [
            {
                "id": channel.id,
                "channel_name": channel.name,
                "url": channel.url,
                "img": channel.profileImg
            }
            for channel in result
        ]
    except SQLAlchemyError as e:
        logger.error(f"Error retrieving channels: {str(e)}")
        raise


def get_channel_url(session: Session, channel_id: int) -> Optional[str]:
    """
    Get channel URL by ID.
    
    Args:
        session: Database session
        channel_id: Channel ID
    
    Returns:
        Channel URL if found, None otherwise
    """
    try:
        result = session.execute(
            select(YtChannel.url).where(YtChannel.id == channel_id)
        )
        return result.scalar_one_or_none()
    except SQLAlchemyError as e:
        logger.error(f"Error retrieving channel URL for ID {channel_id}: {str(e)}")
        raise


def get_channel_name(session: Session, channel_id: int) -> Optional[str]:
    """
    Get channel name by ID.
    
    Args:
        session: Database session
        channel_id: Channel ID
    
    Returns:
        Channel name if found, None otherwise
    """
    try:
        result = session.execute(
            select(YtChannel.name).where(YtChannel.id == channel_id)
        )
        return result.scalar_one_or_none()
    except SQLAlchemyError as e:
        logger.error(f"Error retrieving channel name for ID {channel_id}: {str(e)}")
        raise


# ==================== CHAT OPERATIONS ====================

def add_new_chat(session: Session, title: Optional[str] = None) -> int:
    """
    Add a new chat session (channel-agnostic).
    
    Args:
        session: Database session
        title: Optional chat title/preview
    
    Returns:
        Chat ID
    """
    try:
        chat = Chat(title=title)
        session.add(chat)
        session.flush()
        session.refresh(chat)
        session.commit()
        
        logger.info(f"Added new chat (ID: {chat.id})")
        return chat.id
        
    except SQLAlchemyError as e:
        session.rollback()
        logger.error(f"Error adding chat: {str(e)}")
        raise


def get_chats(session: Session, limit: Optional[int] = None) -> List[Dict]:
    """
    Get chats ordered by most recent activity.
    
    Args:
        session: Database session
        limit: Optional limit on records
    
    Returns:
        List of chat dictionaries
    """
    try:
        query = select(Chat).order_by(Chat.updatedAt.desc())
        if limit:
            query = query.limit(limit)
        result = session.execute(query)
        chats = result.scalars().all()
        return [
            _serialize_chat(chat)
            for chat in chats
        ]
    except SQLAlchemyError as e:
        logger.error(f"Error retrieving chats: {str(e)}")
        raise


def update_chat_label(
    session: Session,
    chat_id: int,
    label: str,
) -> bool:
    """
    Update chat preview text/label.
    
    Args:
        session: Database session
        chat_id: Chat ID
        label: New label text
    
    Returns:
        True if updated, False if chat not found
    """
    try:
        chat_obj = session.query(Chat).filter_by(id=chat_id).first()
        
        if chat_obj:
            chat_obj.title = label
            chat_obj.updatedAt = datetime.datetime.utcnow()
            session.flush()
            session.commit()
            logger.info(f"Updated chat label for chat {chat_id}")
            return True
        else:
            logger.warning(f"Chat not found: chat {chat_id}")
            return False
            
    except SQLAlchemyError as e:
        session.rollback()
        logger.error(f"Error updating chat label: {str(e)}")
        raise


def is_chat_new(session: Session, chat_id: int) -> bool:
    """
    Check if a chat is new (has no messages).
    
    Args:
        session: Database session
        chat_id: Chat ID
    
    Returns:
        True if chat is new (has no messages), False otherwise
    """
    try:
        exists = session.execute(
            select(Message.id).where(Message.chatId == chat_id).limit(1)
        ).scalar_one_or_none()
        return exists is None
    except SQLAlchemyError as e:
        logger.error(f"Error checking if chat is new: {str(e)}")
        raise


# ==================== MESSAGE OPERATIONS ====================

def add_message(
    session: Session,
    chat_id: int,
    msgtype: int,
    message_text: Optional[str] = None,
    parent_message_id: Optional[int] = None,
    channel_id: Optional[int] = None,
    response_metadata: Optional[Dict] = None,
) -> int:
    """
    Insert a message (user prompt or channel response).
    
    Args:
        session: Database session
        chat_id: Chat ID
        msgtype: Message type code
        message_text: Message body
        parent_message_id: Parent user message ID (for channel responses)
        channel_id: Channel ID if this is a channel response
        response_metadata: Optional metadata payload
    
    Returns:
        Message ID
    """
    try:
        message = Message(
            chatId=chat_id,
            parentMessageId=parent_message_id,
            channelId=channel_id,
            msgtype=msgtype,
            messageText=message_text,
            response_metadata=response_metadata,
        )
        
        session.add(message)
        session.flush()
        message_id = message.id
        
        chat_obj = session.query(Chat).filter_by(id=chat_id).first()
        if chat_obj:
            chat_obj.updatedAt = datetime.datetime.utcnow()
        
        session.commit()
        logger.debug(
            "Added message id=%s chat=%s parent=%s channel=%s",
            message_id,
            chat_id,
            parent_message_id,
            channel_id,
        )
        return message_id
    except SQLAlchemyError as e:
        session.rollback()
        logger.error(f"Error adding message: {str(e)}")
        raise


def add_message_channels(
    session: Session,
    message_id: int,
    channel_ids: Sequence[int],
) -> None:
    """
    Persist channel selections for a user prompt message.
    """
    if not channel_ids:
        return
    
    try:
        unique_channels = {cid for cid in channel_ids if cid is not None}
        if not unique_channels:
            return
        
        session.query(MessageChannel).filter_by(messageId=message_id).delete()
        
        session.bulk_save_objects(
            [
                MessageChannel(messageId=message_id, channelId=cid)
                for cid in unique_channels
            ]
        )
        session.commit()
    except SQLAlchemyError as e:
        session.rollback()
        logger.error(f"Error saving message channels: {str(e)}")
        raise


def get_message_channels(session: Session, message_id: int) -> List[int]:
    """
    Retrieve channel IDs linked to a user prompt message.
    """
    try:
        result = session.execute(
            select(MessageChannel.channelId).where(MessageChannel.messageId == message_id)
        )
        return [row[0] for row in result.all()]
    except SQLAlchemyError as e:
        logger.error(f"Error retrieving message channels: {str(e)}")
        raise


def get_a_conversation(
    session: Session,
    chat_id: int,
) -> List[Dict]:
    """
    Return all messages for a chat (ordered chronologically).
    """
    try:
        result = session.execute(
            select(Message)
            .where(Message.chatId == chat_id)
            .order_by(Message.createdAt.asc(), Message.id.asc())
        )
        messages = result.scalars().all()
        
        response: List[Dict] = []
        current_parent: Optional[Dict] = None
        
        for msg in messages:
            serialized = _serialize_message(msg)
            
            if msg.parentMessageId is None:
                current_parent = serialized
                current_parent["responses"] = []
                response.append(current_parent)
                continue
            
            if current_parent is None or current_parent["id"] != msg.parentMessageId:
                current_parent = _serialize_orphan_parent(msg.parentMessageId, msg.createdAt)
                response.append(current_parent)
            
            current_parent.setdefault("responses", []).append(serialized)
        return response
    except SQLAlchemyError as e:
        logger.error(f"Error retrieving conversation: {str(e)}")
        raise

