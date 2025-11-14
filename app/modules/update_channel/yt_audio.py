import yt_dlp
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError
from typing import Optional
from datetime import date
from app.config import AUDIO_DIR
from app.modules.configs.database import (
    video_exists,
    add_ingested,
)
from app.modules.configs.db import get_db_manager
from app.modules.configs.logging_config import get_logger

import logging
import re

# Get logger for this module
logger = get_logger(__name__)


def _download_audio_with_fallback(video_url: str, audio_ydl: YoutubeDL) -> Optional[dict]:
    """
    Download audio with fallback format handling.
    
    Args:
        video_url: URL of the video to download
        audio_ydl: YoutubeDL instance with initial options
        
    Returns:
        Video info dictionary if successful, None if all attempts fail
    """
    # Try multiple format strategies
    format_strategies = [
        'bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best',  # Preferred with fallbacks
        'bestaudio',  # Any audio format
        'best[acodec!=none]/best',  # Best with audio codec
    ]
    
    for strategy_idx, format_strategy in enumerate(format_strategies, 1):
        try:
            # Update format for this attempt
            audio_ydl.params['format'] = format_strategy
            logger.debug(f"Attempt {strategy_idx} for {video_url} with format: {format_strategy}")
            result = audio_ydl.extract_info(video_url, download=True)
            if result:
                logger.info(f"Successfully downloaded {video_url} using format strategy {strategy_idx}")
                return result
        except DownloadError as e:
            error_msg = str(e)
            # Check if it's a format-related error
            if "Requested format is not available" in error_msg or "format" in error_msg.lower():
                if strategy_idx < len(format_strategies):
                    logger.warning(f"Format strategy {strategy_idx} failed for {video_url}: {error_msg[:100]}")
                    continue  # Try next strategy
                else:
                    logger.error(f"All format strategies failed for {video_url}: {error_msg[:100]}")
                    return None
            else:
                # Non-format error, log and return None
                logger.error(f"Download error for {video_url} (not format-related): {error_msg[:100]}")
                return None
        except Exception as e:
            # Catch any other unexpected errors
            logger.error(f"Unexpected error downloading {video_url}: {str(e)[:100]}", exc_info=True)
            return None
    
    logger.error(f"All download attempts failed for {video_url}")
    return None


def get_audios(channel_link: str, n_videos=5) -> list[str]:
    ingested_videos_url = []
    
    # Use yt-dlp with proper limits to avoid extracting all videos
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': True,
        'playlistend': n_videos,  # Limit playlist extraction
        'playlist_items': f'1-{n_videos}',  # Explicitly specify range
        'ignoreerrors': True,  # Continue on errors
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # Extract channel info with limited video extraction
            logger.info(f"Extracting up to {n_videos} videos from channel: {channel_link}")
            channel_info = ydl.extract_info(channel_link, download=False)
            
            if not channel_info:
                logger.error(f"Could not extract channel information from: {channel_link}")
                return []
            
            channel_name = channel_info.get('uploader', channel_info.get('channel', 'Unknown Channel'))
            logger.info(f"Processing videos from: {channel_name}")
            
            # Get video entries (should be limited by playlistend)
            entries = channel_info.get('entries', [])
            if not entries:
                logger.error(f"No videos available for {channel_name} channel")
                return []
            
            # Ensure we only process the requested number of videos
            actual_videos = entries[:n_videos]
            logger.info(f"Found {len(actual_videos)} videos to process (requested: {n_videos})")
            
            # Process videos
            for i, entry in enumerate(actual_videos, 1):
                if not entry:
                    continue
                    
                video_url = entry.get('url', entry.get('webpage_url', None))
                if not video_url:
                    continue
                
                logger.info(f"Processing video {i}/{len(actual_videos)}: {video_url}")
                
                try:
                    # Use new session management
                    db_manager = get_db_manager()
                    with db_manager.session_scope() as session:
                        print(f"Processing video {i}/{len(actual_videos)}: {video_url}")
                        if not video_exists(session, str(video_url)):
                            # Download audio using yt-dlp with flexible format selection
                            audio_opts = {
                                'format': 'bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best',  # Multiple fallback options
                                'outtmpl': f'{AUDIO_DIR}/%(id)s.%(ext)s',
                                'quiet': False,
                                'no_warnings': False,
                                'ignoreerrors': True,  # Continue on format errors
                                'no_check_certificate': False,
                                'prefer_insecure': False,
                            }
                            
                            try:
                                with yt_dlp.YoutubeDL(audio_opts) as audio_ydl:
                                    logger.info(f"Downloading audio from: {video_url}")
                                    video_info = _download_audio_with_fallback(video_url, audio_ydl)
                                    
                                    if video_info:
                                        video_title = video_info.get('title', 'Unknown Title')
                                        video_id = video_info.get('id', 'unknown_id')
                                        publish_date = video_info.get('upload_date', 'Unknown')
                                        
                                        print(f"✓ Video {i} downloaded: {video_title}")
                                        logger.info(f"Successfully downloaded: {video_title} ({video_url})")
                                        
                                        _ = add_ingested(
                                            session,
                                            video_title,
                                            video_url,
                                            publish_date,
                                            date.today(),
                                            1,
                                        )
                                        
                                        ingested_videos_url.append(video_url)
                                    else:
                                        logger.warning(f"Failed to download audio for video {video_url} - video_info is None")
                            except Exception as download_error:
                                # Handle download-specific errors
                                error_msg = f"Download failed for video {video_url}: {str(download_error)}"
                                logger.error(error_msg, exc_info=True)
                                # Continue to next video instead of breaking
                        else:
                            logger.info(f"Video already exists in database: {video_url}")
                            print(f"Video already exists: {video_url}")
                            
                except Exception as e:
                    error_msg = f"Failed to process video {video_url}: {str(e)}"
                    print(f"Error: {error_msg}")
                    logger.error(error_msg, exc_info=True)
                    # Continue to next video instead of breaking the entire loop
                    
    except Exception as e:
        error_msg = f"Error processing channel {channel_link}: {str(e)}"
        print(f"Error: {error_msg}")
        logger.error(error_msg, exc_info=True)

    logger.info(f"Completed processing. Successfully processed {len(ingested_videos_url)} videos.")
    return ingested_videos_url


def get_audios_efficient(channel_link: str, n_videos=5) -> list[str]:
    """
    More efficient method to get videos from YouTube channels.
    This method tries to use the /videos tab which is more reliable for limiting results.
    """
    ingested_videos_url = []
    videos = []
    
    # Try different approaches to get limited video results
    approaches = [
        # Approach 1: Use /videos tab with explicit limits
        lambda: _extract_from_videos_tab(channel_link, n_videos),
        # Approach 2: Use uploads playlist with limits
        lambda: _extract_from_uploads_playlist(channel_link, n_videos),
        # Approach 3: Fallback to direct channel with strict limits
        lambda: _extract_direct_channel(channel_link, n_videos),
    ]
    
    for i, approach in enumerate(approaches, 1):
        try:
            logger.info(f"Trying approach {i} for channel: {channel_link}")
            videos_objs = approach()
            if videos_objs and len(videos_objs) > 0:
                # Append in videos
                for video_obj in videos_objs:
                    videos.append(video_obj)
                logger.info(f"Successfully extracted {len(videos)} videos using approach {i}")
                ingested_videos_url = _process_videos_for_download(videos, n_videos)
                
                if len(videos) >= n_videos:
                    break
        except Exception as e:
            logger.warning(f"Approach {i} failed: {str(e)}")
            continue
    
    if not ingested_videos_url:
        logger.error(f"All approaches failed for channel: {channel_link}")
    
    return ingested_videos_url


def _extract_from_videos_tab(channel_link: str, n_videos: int) -> list:
    """Extract videos from the /videos tab (most reliable for limiting results)."""
    # Ensure we're using the /videos tab
    if '/videos' not in channel_link:
        if channel_link.endswith('/'):
            videos_url = channel_link + 'videos'
        else:
            videos_url = channel_link + '/videos'
    else:
        videos_url = channel_link
    
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': True,
        'playlistend': n_videos,
        'playlist_items': f'1-{n_videos}',
        'ignoreerrors': True,
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        logger.info(f"Extracting from videos tab: {videos_url}")
        info = ydl.extract_info(videos_url, download=False)
        return info.get('entries', []) if info else []


def _extract_from_uploads_playlist(channel_link: str, n_videos: int) -> list:
    """Extract from uploads playlist (alternative method)."""
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': True,
        'playlistend': n_videos,
        'playlist_items': f'1-{n_videos}',
        'ignoreerrors': True,
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        # First get channel info to find uploads playlist
        channel_info = ydl.extract_info(channel_link, download=False)
        if not channel_info:
            return []
        
        # Look for uploads playlist
        channel_id = channel_info.get('channel_id') or channel_info.get('uploader_id')
        if channel_id:
            uploads_url = f"https://www.youtube.com/playlist?list=UU{channel_id[2:]}"
            logger.info(f"Trying uploads playlist: {uploads_url}")
            
            try:
                playlist_info = ydl.extract_info(uploads_url, download=False)
                return playlist_info.get('entries', []) if playlist_info else []
            except:
                pass
        
        # Fallback to direct entries
        return channel_info.get('entries', [])[:n_videos] if channel_info else []


def _extract_direct_channel(channel_link: str, n_videos: int) -> list:
    """Direct channel extraction with strict limits (fallback method)."""
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'extract_flat': True,
        'playlistend': n_videos,
        'playlist_items': f'1-{n_videos}',
        'ignoreerrors': True,
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        logger.info(f"Direct channel extraction: {channel_link}")
        channel_info = ydl.extract_info(channel_link, download=False)
        return channel_info.get('entries', [])[:n_videos] if channel_info else []


def _process_videos_for_download(videos: list, n_videos: int) -> list[str]:
    """Process extracted videos and download audio."""
    ingested_videos_url = []
    
    # Limit to requested number
    videos_to_process = videos[:n_videos]
    logger.info(f"Processing {len(videos_to_process)} videos for download")
    
    for i, video in enumerate(videos_to_process, 1):
        if not video:
            continue
            
        video_url = video.get('url', video.get('webpage_url', None))
        if not video_url:
            continue
        
        logger.info(f"Processing video {i}/{len(videos_to_process)}: {video_url}")
        
        try:
            # Use new session management
            db_manager = get_db_manager()
            with db_manager.session_scope() as session:
                if not video_exists(session, str(video_url)):
                    # Download audio with flexible format selection
                    audio_opts = {
                        'format': 'bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best',  # Multiple fallback options
                        'outtmpl': f'{AUDIO_DIR}/%(id)s.%(ext)s',
                        'quiet': False,
                        'no_warnings': False,
                        'ignoreerrors': True,  # Continue on format errors
                        'no_check_certificate': False,
                        'prefer_insecure': False,
                    }
                    
                    try:
                        with yt_dlp.YoutubeDL(audio_opts) as audio_ydl:
                            logger.info(f"Downloading audio from: {video_url}")
                            video_info = _download_audio_with_fallback(video_url, audio_ydl)
                            
                            if video_info:
                                video_title = video_info.get('title', 'Unknown Title')
                                video_id = video_info.get('id', 'unknown_id')
                                publish_date = video_info.get('upload_date', 'Unknown')
                                
                                print(f"✓ Video {i} downloaded: {video_title}")
                                logger.info(f"Successfully downloaded: {video_title} ({video_url})")
                                
                                _ = add_ingested(
                                    session,
                                    video_title,
                                    video_url,
                                    publish_date,
                                    date.today(),
                                    1,
                                )
                                
                                ingested_videos_url.append(video_url)
                            else:
                                logger.warning(f"Failed to download audio for video {video_url} - video_info is None")
                    except Exception as download_error:
                        # Handle download-specific errors
                        error_msg = f"Download failed for video {video_url}: {str(download_error)}"
                        logger.error(error_msg, exc_info=True)
                        # Continue to next video instead of breaking
                else:
                    logger.info(f"Video already exists in database: {video_url}")
                    print(f"Video already exists: {video_url}")
                    ingested_videos_url.append(video_url)
                    
        except Exception as e:
            error_msg = f"Failed to process video {video_url}: {str(e)}"
            print(f"Error: {error_msg}")
            logger.error(error_msg, exc_info=True)
            # Continue to next video instead of breaking the entire loop
    
    logger.info(f"Completed processing. Successfully processed {len(ingested_videos_url)} videos.")
    return ingested_videos_url


def _download_single_video_audio(video_url: str, session) -> bool:
    """
    Download audio for a single video and add it to the database.
    
    Args:
        video_url: URL of the video to download
        session: Database session
        
    Returns:
        bool: True if download was successful, False otherwise
    """
    try:
        # Check if video already exists
        if video_exists(session, str(video_url)):
            logger.info(f"Video already exists in database: {video_url}")
            return True
        
        # Download audio using yt-dlp with flexible format selection
        audio_opts = {
            'format': 'bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best',  # Multiple fallback options
            'outtmpl': f'{AUDIO_DIR}/%(id)s.%(ext)s',
            'quiet': False,
            'no_warnings': False,
            'ignoreerrors': True,  # Continue on format errors
            'no_check_certificate': False,
            'prefer_insecure': False,
        }
        
        with yt_dlp.YoutubeDL(audio_opts) as audio_ydl:
            logger.info(f"Downloading audio from: {video_url}")
            video_info = _download_audio_with_fallback(video_url, audio_ydl)
            
            if video_info:
                video_title = video_info.get('title', 'Unknown Title')
                video_id = video_info.get('id', 'unknown_id')
                publish_date = video_info.get('upload_date', 'Unknown')
                
                print(f"✓ Video downloaded: {video_title}")
                logger.info(f"Successfully downloaded: {video_title} ({video_url})")
                
                # Add to database
                _ = add_ingested(
                    session,
                    video_title,
                    video_url,
                    publish_date,
                    date.today(),
                    1,  # Status: Download completed
                )
                
                return True
            else:
                logger.error(f"Failed to extract video info from: {video_url}")
                return False
                
    except Exception as e:
        error_msg = f"Failed to download audio for {video_url}: {str(e)}"
        print(f"Error: {error_msg}")
        logger.error(error_msg, exc_info=True)
        return False
