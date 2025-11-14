from typing import Union, Tuple, List, Dict, Optional
from app.modules.configs.logging_config import get_logger
import yt_dlp
from app.modules.update_channel.YoutubeChannelScraper import YouTubeChannelScraper
from app.modules.configs.database import (
    add_new_channel,
    get_db_session,
    get_channels,
    get_chats,
    get_a_conversation,
)
from app.modules.configs.db import get_db_manager

logger = get_logger(__name__)

def get_channel_avatar_url(channel_url):
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'extract_flat': True,  # This prevents loading all videos
        'playlist_items': '1',  # Only extract first item to get channel info
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(channel_url, download=False)
            
            # Channel avatar/thumbnail URLs are in the 'thumbnails' field
            if 'thumbnails' in info:
                thumbnails = info['thumbnails']
                # Get the highest quality thumbnail
                if thumbnails:
                    avatar_url = thumbnails[-1]['url']  # Last one is usually highest quality
                    return avatar_url
                    
        except Exception as e:
            print(f"Error: {e}")
            return None

def get_channel_name(url: str) -> Union[str, None]:
    try:
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'extract_flat': True,  # Keep this True to avoid loading all videos
            'playlist_items': '1',  # Only extract first item to get channel info
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            channel_info = ydl.extract_info(url, download=False)
            if channel_info:
                # Try different possible fields for channel name
                channel_name = (
                    channel_info.get('uploader') or 
                    channel_info.get('channel') or 
                    channel_info.get('uploader_id') or
                    channel_info.get('channel_id')
                )
                return channel_name
            return None
    except Exception as e:
        print(f"Error in fetching channel name from URL: {e}")
        return None

# Alternative approach - extract from a single video instead of the entire channel
def get_channel_info_from_video(channel_url):
    """
    More efficient approach: get channel info from the latest video instead of the entire channel
    """
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'extract_flat': True,
        'playlist_items': '1',  # Only get the first/latest video
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            # Get channel's latest video first
            info = ydl.extract_info(channel_url, download=False)
            
            if 'entries' in info and info['entries']:
                # Get the first video URL
                first_video_url = info['entries'][0]['url']
                
                # Now extract detailed info from just this one video
                ydl_opts_detailed = {
                    'quiet': True,
                    'no_warnings': True,
                    'skip_download': True,
                }
                
                with yt_dlp.YoutubeDL(ydl_opts_detailed) as ydl_detailed:
                    video_info = ydl_detailed.extract_info(first_video_url, download=False)
                    
                    return {
                        'channel_name': video_info.get('uploader', video_info.get('channel')),
                        'channel_avatar': video_info.get('uploader_avatar_url') or 
                                        (video_info.get('thumbnails', [{}])[-1].get('url') if video_info.get('thumbnails') else None),
                        'channel_id': video_info.get('channel_id'),
                        'channel_url': video_info.get('channel_url')
                    }
                    
        except Exception as e:
            print(f"Error: {e}")
            return None


def add_channel(url: str) -> Union[Tuple[int, str, str], Tuple[()], None]:
    """
    Add a new YouTube channel to the database.
    
    Args:
        url: YouTube channel URL
        
    Returns:
        Tuple of (channel_id, channel_name, profile_img_url) if added successfully,
        Empty tuple () if channel already exists,
        None if unable to fetch channel information
        
    Raises:
        Exception: If unable to fetch channel information
    """
    try:
        logger.info(f"Attempting to add channel: {url}")
        
        # Fetch channel information
        channel_profile_url = get_channel_avatar_url(url)
        channel_name = get_channel_name(url)
        
        if not channel_name or not channel_profile_url:
            logger.warning(f"Unable to fetch channel information for URL: {url}")
            raise Exception("Unable to fetch channel name or profile image from URL")
        
        # Add channel to database
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            channel_id = add_new_channel(session, url, channel_name, channel_profile_url)
            
            if channel_id:
                logger.info(f"Channel added successfully: {channel_name} (ID: {channel_id})")
                return (channel_id, channel_name, channel_profile_url)
            else:
                logger.info(f"Channel already exists: {url}")
                return ()
                
    except Exception as e:
        logger.error(f"Error adding channel {url}: {str(e)}", exc_info=True)
        return None


def get_all_channels() -> List[Dict]:
    """
    Get all channels from the database.
    
    Returns:
        List of channel dictionaries with keys: id, channel_name, url, img
        
    Raises:
        Exception: If database query fails
    """
    try:
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            result = get_channels(session)
            logger.info(f"Retrieved {len(result) if result else 0} channels from database")
            return result or []
    except Exception as e:
        logger.error(f"Error retrieving channels from database: {str(e)}", exc_info=True)
        raise Exception(f"Unable to load channels: {str(e)}") from e


def get_all_chats(channel_id: int) -> List[Dict]:
    """
    Get all chats for a channel.
    
    Args:
        channel_id: Channel ID
        
    Returns:
        List of chat dictionaries with keys: id, previewText
        
    Raises:
        Exception: If database query fails
    """
    try:
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            result = get_chats(session, channel_id)
            logger.info(f"Retrieved {len(result) if result else 0} chats for channel {channel_id}")
            return result or []
    except Exception as e:
        logger.error(f"Error retrieving chats for channel {channel_id}: {str(e)}", exc_info=True)
        raise Exception(f"Unable to load chats: {str(e)}") from e


def get_conversation(channel_id: int, chat_id: int) -> List[Dict]:
    """
    Get conversation messages for a chat.
    
    Args:
        channel_id: Channel ID
        chat_id: Chat ID
        
    Returns:
        List of message dictionaries with keys: id, msgType, msgText, metadata
        
    Raises:
        Exception: If database query fails
    """
    try:
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            result = get_a_conversation(session, channel_id, chat_id)
            logger.info(f"Retrieved {len(result) if result else 0} messages for chat {chat_id} in channel {channel_id}")
            return result or []
    except Exception as e:
        logger.error(f"Error retrieving conversation for channel {channel_id}, chat {chat_id}: {str(e)}", exc_info=True)
        raise Exception(f"Unable to get conversation: {str(e)}") from e
