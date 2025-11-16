"""
Database Operations

All database CRUD operations with proper error handling and transaction management.
"""

import datetime
from app.modules.configs.logging_config import get_logger
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.modules.configs.db.models import (
    Status,
    Ingested,
    YtChannel,
    Chat,
    MsgType,
    Conversation,
)

logger = get_logger(__name__)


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
    channel_profile_url: str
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
            channelUrl=url,
            channelName=channel_name,
            profile=channel_profile_url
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

def add_new_chat(session: Session, channel_id: int, preview_text: str = "New Chat") -> int:
    """
    Add a new chat session.
    
    New chats are created with isNew=True, which will be set to False
    when the first message is added.
    
    Args:
        session: Database session
        channel_id: Channel ID
        preview_text: Preview text for the chat
    
    Returns:
        Chat ID
    """
    try:
        yt_chat = Chat(
            channelId=channel_id,
            previewText=preview_text,
            isNew=True  # New chat starts as new
        )
        
        session.add(yt_chat)
        session.flush()
        session.refresh(yt_chat)
        session.commit()
        
        logger.info(f"Added new chat for channel {channel_id} (ID: {yt_chat.id}, isNew=True)")
        return yt_chat.id
        
    except SQLAlchemyError as e:
        session.rollback()
        logger.error(f"Error adding chat for channel {channel_id}: {str(e)}")
        raise


def get_chats(session: Session, channel_id: int) -> List[Dict]:
    """
    Get all chats for a channel.
    
    Args:
        session: Database session
        channel_id: Channel ID
    
    Returns:
        List of chat dictionaries
    """
    try:
        result = session.execute(
            select(Chat).where(Chat.channelId == channel_id)
        )
        chats = result.scalars().all()
        return [
            {
                "id": chat.id,
                "previewText": chat.previewText,
                "isNew": chat.isNew
            }
            for chat in chats
        ]
    except SQLAlchemyError as e:
        logger.error(f"Error retrieving chats for channel {channel_id}: {str(e)}")
        raise


def update_chat_label(
    session: Session,
    channel_id: int,
    chat_id: int,
    label: str
) -> bool:
    """
    Update chat preview text/label.
    
    Args:
        session: Database session
        channel_id: Channel ID
        chat_id: Chat ID
        label: New label text
    
    Returns:
        True if updated, False if chat not found
    """
    try:
        chat_obj = session.query(Chat).filter_by(
            channelId=channel_id,
            id=chat_id
        ).first()
        
        if chat_obj:
            chat_obj.previewText = label
            session.flush()
            session.commit()
            logger.info(f"Updated chat label for chat {chat_id} of channel {channel_id}")
            return True
        else:
            logger.warning(f"Chat not found: channel {channel_id}, chat {chat_id}")
            return False
            
    except SQLAlchemyError as e:
        session.rollback()
        logger.error(f"Error updating chat label: {str(e)}")
        raise


def is_chat_new(session: Session, channel_id: int, chat_id: int) -> bool:
    """
    Check if a chat is new (has no messages).
    
    This is a lightweight operation that reads the isNew flag from the chat table,
    avoiding any queries to the conversation table.
    
    Args:
        session: Database session
        channel_id: Channel ID
        chat_id: Chat ID
    
    Returns:
        True if chat is new (has no messages), False otherwise
    """
    try:
        result = session.execute(
            select(Chat.isNew).where(
                (Chat.channelId == channel_id) &
                (Chat.id == chat_id)
            )
        )
        is_new = result.scalar_one_or_none()
        
        # If chat doesn't exist, return False (not new)
        if is_new is None:
            logger.warning(f"Chat not found: channel {channel_id}, chat {chat_id}")
            return False
        
        return bool(is_new)
    except SQLAlchemyError as e:
        logger.error(f"Error checking if chat is new: {str(e)}")
        raise


# ==================== CONVERSATION OPERATIONS ====================

def add_message(
    session: Session,
    channel_id: int,
    chat_id: int,
    msgtype: int,
    message_text: str,
    response_metadata: Optional[Dict] = None,
) -> int:
    """
    Add a new conversation message.
    
    When the first message is added, the chat's isNew flag is set to False.
    
    Args:
        session: Database session
        channel_id: Channel ID
        chat_id: Chat ID
        msgtype: Message type code
        message_text: Message text
        response_metadata: Optional response metadata dictionary
    
    Returns:
        Message ID
    """
    try:
        # Check if this is the first message (chat is new)
        chat_obj = session.query(Chat).filter_by(
            channelId=channel_id,
            id=chat_id
        ).first()
        
        # If chat is new, mark it as not new after adding first message
        is_first_message = chat_obj and chat_obj.isNew
        
        message = Conversation(
            channelId=channel_id,
            chatId=chat_id,
            msgtype=msgtype,
            messageText=message_text,
            response_metadata=response_metadata
        )
        
        session.add(message)
        session.flush()  # Trigger generates the ID here (BEFORE INSERT trigger)
        
        # The database trigger sets the ID during flush, but SQLAlchemy refresh() fails
        # Query the max ID for this chat to get the trigger-generated ID
        from sqlalchemy import func
        result = session.execute(
            select(func.max(Conversation.id)).where(
                (Conversation.channelId == channel_id) &
                (Conversation.chatId == chat_id)
            )
        )
        message_id = result.scalar()
        
        if not message_id:
            raise SQLAlchemyError("Could not retrieve message ID after insert - trigger may have failed")
        
        # Update chat state if this is the first message
        if is_first_message:
            chat_obj.isNew = False
            logger.debug(f"Marked chat {chat_id} of channel {channel_id} as not new (first message added)")
        
        session.commit()
        
        logger.debug(f"Added message to chat {chat_id} of channel {channel_id} (ID: {message_id})")
        return message_id
        
    except SQLAlchemyError as e:
        session.rollback()
        logger.error(f"Error adding message: {str(e)}")
        raise


def get_a_conversation(
    session: Session,
    channel_id: int,
    chat_id: int
) -> List[Dict]:
    """
    Get all messages in a conversation.
    
    Args:
        session: Database session
        channel_id: Channel ID
        chat_id: Chat ID
    
    Returns:
        List of message dictionaries
    """
    try:
        result = session.execute(
            select(Conversation)
            .where(
                (Conversation.channelId == channel_id) &
                (Conversation.chatId == chat_id)
            )
            .order_by(Conversation.id.asc())
        )
        messages = result.scalars().all()
        
        return [
            {
                "id": msg.id,
                "msgType": msg.msgtype,
                "msgText": msg.messageText,
                "metadata": (
                    msg.response_metadata.get("metadata")
                    if msg.response_metadata and "metadata" in msg.response_metadata
                    else None
                ),
            }
            for msg in messages
        ]
    except SQLAlchemyError as e:
        logger.error(f"Error retrieving conversation: {str(e)}")
        raise

