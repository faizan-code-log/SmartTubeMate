from typing import Union, Tuple
import yt_dlp
from app.modules.update_channel.YoutubeChannelScraper import YouTubeChannelScraper
from app.modules.configs.database import (
    add_new_channel,
    get_db_session,
    get_channels,
    get_chats,
    get_a_conversation,
)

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


def add_channel(url: str) -> Union[Tuple, None]:
    try:
        id = None
        channel_profile_url = get_channel_avatar_url(url)
        channel_name = get_channel_name(url)
        if channel_name and channel_profile_url:
            for session in get_db_session():
                id = add_new_channel(session, url, channel_name, channel_profile_url)
            if id:
                return (id, channel_name, channel_profile_url)
            else:
                return ()
        else:
            raise Exception("Unable to fetch channel name from URL")
    except Exception as e:
        print(f"Error: {e.__str__()}")
        return None


def get_all_channels():
    try:
        result = None
        for session in get_db_session():
            result = get_channels(session)
        return result
    except Exception as e:
        raise Exception(f"Unable to load channels: {e.__str__()}")


def get_all_chats(channel_id: str):
    try:
        result = None
        for session in get_db_session():
            result = get_chats(session, channel_id)
        return result
    except Exception as e:
        raise Exception(f"Unable to load chats: {e.__str__()}")


def get_conversation(channel_id: int, chat_id: int):
    try:
        result = None
        for session in get_db_session():
            result = get_a_conversation(session, channel_id, chat_id)
        return result
    except Exception as e:
        raise Exception(f"Unable to get conversation: {e.__str__()}")
