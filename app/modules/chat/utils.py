from typing import Union, List, Optional
from app.modules.configs.logging_config import get_logger
from app.modules.configs.database import (
    get_channel_url,
    get_channel_name,
    add_message,
    add_message_channels,
    get_message_channels,
    add_new_chat,
    update_chat_label,
    is_chat_new,
)
from app.modules.configs.db import get_db_manager

logger = get_logger(__name__)


def get_channel_collection(channel_id: int) -> str:
    """
    Get collection name for a channel.
    
    Args:
        channel_id: Channel ID
        
    Returns:
        Collection name (last part of channel URL)
    """
    try:
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            channel_url = get_channel_url(session=session, channel_id=channel_id)
            if not channel_url:
                logger.warning(f"Channel URL not found for channel {channel_id}")
                return ""
            collection = channel_url.split("/")[-1]
            logger.debug(f"Collection '{collection}' loaded for channel {channel_id}")
            return collection
    except Exception as e:
        logger.error(f"Error getting collection for channel {channel_id}: {str(e)}", exc_info=True)
        raise


def get_channel(channel_id: int) -> str:
    """
    Get channel name by channel ID.
    
    Args:
        channel_id: Channel ID
        
    Returns:
        Channel name
    """
    try:
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            channel_name = get_channel_name(session, channel_id)
            if not channel_name:
                logger.warning(f"Channel name not found for channel {channel_id}")
                return ""
            return channel_name
    except Exception as e:
        logger.error(f"Error getting channel name for channel {channel_id}: {str(e)}", exc_info=True)
        raise


def add_message_text(
    channel_id: Optional[int],
    chat_id: int,
    msg: str,
    msgtype: int,
    docs: List = None,
    parent_message_id: Optional[int] = None,
) -> Optional[int]:
    """
    Add a message to a chat conversation.
    
    Args:
        channel_id: Channel ID producing the response (ignored for user prompts)
        chat_id: Chat ID
        msg: Message text
        msgtype: Message type (1 for user, 2 for bot)
        docs: Optional list of document metadata
        parent_message_id: Parent user message (for channel responses)
        
    Returns:
        Message ID if successful, None otherwise
    """
    try:
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            docs_dict = None
            if docs:
                docs_dict = {
                    "metadata": [
                        {
                            "start": doc["start"],
                            "end": doc["end"],
                            "title": doc["title"],
                            "video_id": doc.get("video_id", ""),
                        }
                        for doc in docs
                    ]
                }
                logger.debug(f"Adding message with {len(docs)} document references")
            
            response_channel_id = channel_id if msgtype != 1 else None
            message_id = add_message(
                session=session,
                chat_id=chat_id,
                msgtype=msgtype,
                message_text=msg,
                parent_message_id=parent_message_id,
                channel_id=response_channel_id,
                response_metadata=docs_dict,
            )
            logger.info(
                "Successfully added message %s to chat %s (channel=%s)",
                message_id,
                chat_id,
                response_channel_id,
            )
            return message_id
    except Exception as e:
        logger.error(
            f"Error adding message to chat {chat_id} (channel {channel_id}): {str(e)}",
            exc_info=True,
        )
        return None


def add_chat(channel_id: Optional[int] = None, title: Optional[str] = None) -> Optional[int]:
    """
    Add a new chat for a channel.
    
    Args:
        channel_id: Channel ID
        
    Returns:
        Chat ID if created successfully, None otherwise
        
    Raises:
        Exception: If database operation fails
    """
    try:
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            chat_id = add_new_chat(session, title)
            logger.info(f"Successfully created chat {chat_id} (requested channel {channel_id})")
            return chat_id
    except Exception as e:
        logger.error(f"Error creating chat for channel {channel_id}: {str(e)}", exc_info=True)
        return None


def update_chat_label_display(channel_id: Optional[int], chat_id: int, label: str) -> None:
    """
    Update the display label for a chat.
    
    Args:
        channel_id: Channel ID
        chat_id: Chat ID
        label: New label (truncated to 20 characters)
    """
    try:
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            update_chat_label(session, chat_id, label[:20])
            logger.info(f"Successfully updated chat label for chat {chat_id}")
    except Exception as e:
        logger.error(f"Error updating chat label for chat {chat_id}: {str(e)}", exc_info=True)
        raise


def is_new_chat(channel_id: Optional[int], chat_id: int) -> bool:
    """
    Check if a chat is new (has no messages).
    
    This reads the isNew flag from the chat table, which is much more efficient
    than querying the conversation table. The flag is automatically set to False
    when the first message is added.
    
    Args:
        channel_id: Channel ID
        chat_id: Chat ID
        
    Returns:
        True if chat is new (has no messages), False otherwise
    """
    try:
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            is_new = is_chat_new(session, chat_id)
            logger.debug(f"Chat {chat_id} isNew={is_new}")
            return is_new
    except Exception as e:
        logger.error(f"Error checking if chat is new: {str(e)}", exc_info=True)
        return False


def save_message_channel_links(message_id: int, channel_ids: List[int]) -> None:
    """
    Persist channel selections for a user message.
    """
    try:
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            add_message_channels(session, message_id, channel_ids)
            logger.debug(
                "Saved %d channel links for message %s",
                len(channel_ids),
                message_id,
            )
    except Exception as e:
        logger.error(f"Error saving message channel links: {str(e)}", exc_info=True)
        raise


def get_message_channel_links(message_id: int) -> List[int]:
    """
    Return channel IDs associated with a user message.
    """
    try:
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            return get_message_channels(session, message_id)
    except Exception as e:
        logger.error(f"Error fetching message channel links: {str(e)}", exc_info=True)
        return []
