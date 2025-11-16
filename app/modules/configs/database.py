"""
Database Module (Backward Compatibility Layer)

This module maintains backward compatibility with existing code
while using the new refactored database structure.

For new code, prefer importing from app.modules.configs.db directly.
"""

import datetime
from typing import Generator, List, Dict, Optional

# Import from new structure
from app.modules.configs.db.connection import (
    get_db_session as _get_db_session,
    get_db_manager,
)
from app.modules.configs.db.models import (
    Base,
    Status,
    Ingested,
    YtChannel,
    Chat,
    MsgType,
    Conversation,
)
from app.modules.configs.db.operations import (
    add_ingested,
    get_video_status,
    update_ingested_status,
    video_exists,
    get_title_by_url,
    get_publish_date,
    add_new_channel,
    get_channels,
    get_channel_url,
    get_channel_name,
    add_new_chat,
    get_chats,
    update_chat_label,
    add_message,
    get_a_conversation,
    is_chat_new,
)

# Backward compatibility exports
from sqlalchemy.orm import Session

# Maintain backward compatibility for ENGINE and Session
from app.modules.configs.db.connection import ENGINE, Session


def get_db_session() -> Generator[Session, None, None]:
    """
    Get database session generator (backward compatible).
    
    This function maintains backward compatibility with existing code.
    """
    return _get_db_session()


# Export all operations for backward compatibility
__all__ = [
    # Session management
    "get_db_session",
    "Session",
    "ENGINE",
    # Models
    "Base",
    "Status",
    "Ingested",
    "YtChannel",
    "Chat",
    "MsgType",
    "Conversation",
    # Operations
    "add_ingested",
    "get_video_status",
    "update_ingested_status",
    "video_exists",
    "get_title_by_url",
    "get_publish_date",
    "add_new_channel",
    "get_channels",
    "get_channel_url",
    "get_channel_name",
    "add_new_chat",
    "get_chats",
    "update_chat_label",
    "add_message",
    "get_a_conversation",
    "is_chat_new",
]

# Handle backward compatibility for add_message
# Old code uses: add_message(db, channel_id, chat_id, msgtype, messageText, docs)
# New code uses: add_message(session, channel_id, chat_id, msgtype, message_text, response_metadata)
def add_message_compat(
    db: Session,
    channel_id: int,
    chat_id: int,
    msgtype: int,
    messageText: str,
    docs: Dict = None,
) -> int:
    """
    Backward compatible add_message function.
    Handles both old parameter names (messageText, docs) and new ones.
    """
    from app.modules.configs.db.operations import add_message as _add_message
    return _add_message(
        session=db,
        channel_id=channel_id,
        chat_id=chat_id,
        msgtype=msgtype,
        message_text=messageText,
        response_metadata=docs,
    )

# Override add_message with compatible version
add_message = add_message_compat
