from typing import Union, List, Optional
import logging
from app.modules.configs.database import (
    get_channel_url,
    get_db_session,
    get_channel_name,
    add_message,
    add_new_chat,
    update_chat_label,
)
from app.modules.configs.db import get_db_manager

logger = logging.getLogger(__name__)


def get_channel_collection(channel_id: int) -> str:
    collection = None
    for session in get_db_session():
        collection = get_channel_url(session=session, channel_id=channel_id).split("/")[-1]
    print(collection + "loaded")
    return collection


def get_channel(channel_id: int) -> str:
    channel_name = None
    for session in get_db_session():
        channel_name = get_channel_name(session, channel_id)
    return channel_name


def add_message_text(
    channel_id: int, chat_id: int, msg: str, msgtype: int, docs: List = None
) -> int:
    id = None
    docs_dict = None
    for session in get_db_session():
        if docs:
            docs = [
                {
                    "start": doc["start"] ,
                    "end": doc["end"],
                    "title": doc["title"],
                    "video_id": doc["video_id"] if doc.get("video_id") else "" ,
                }
                for doc in docs
            ]
            docs_dict = {"metadata": docs}
            print(docs)
        id = add_message(session, channel_id, chat_id, msgtype, msg, docs_dict)
    return id


def add_chat(channel_id: int) -> Optional[int]:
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
            chat_id = add_new_chat(session, channel_id)
            logger.info(f"Successfully created chat {chat_id} for channel {channel_id}")
            return chat_id
    except Exception as e:
        logger.error(f"Error creating chat for channel {channel_id}: {str(e)}", exc_info=True)
        return None


def update_chat_label_display(channel_id: int, chat_id: int, label: str) -> None:
    try:
        for session in get_db_session():
            update_chat_label(session, channel_id, chat_id, label[:20])
    except Exception as e:
        print(f"Error: Unable to update chat label {e.__str__()}")
