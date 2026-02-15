"""
Database Module

Production-ready database management with connection pooling,
proper session management, and comprehensive error handling.
"""

from app.modules.configs.db.connection import (
    DatabaseManager,
    get_db_manager,
    get_db_session,
    DatabaseConfig,
)
from app.modules.configs.db.models import (
    Base,
    Status,
    Ingested,
    YtChannel,
    Chat,
    MsgType,
    Message,
    MessageChannel,
)
from app.modules.configs.db.operations import (
    # Ingested operations
    add_ingested,
    get_video_status,
    update_ingested_status,
    video_exists,
    get_title_by_url,
    get_publish_date,
    # Channel operations
    add_new_channel,
    get_channels,
    get_channel_url,
    get_channel_name,
    # Chat operations
    add_new_chat,
    get_chats,
    update_chat_label,
    # Conversation operations
    add_message,
    get_a_conversation,
)

__all__ = [
    # Connection
    "DatabaseManager",
    "get_db_manager",
    "get_db_session",
    "DatabaseConfig",
    # Models
    "Base",
    "Status",
    "Ingested",
    "YtChannel",
    "Chat",
    "MsgType",
    "Message",
    "MessageChannel",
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
]

