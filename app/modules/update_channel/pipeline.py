from typing import Union, List, Optional
from app.modules.update_channel.yt_audio import get_audios_efficient
from app.modules.update_channel.yt_transcription import transcribe_video
from app.modules.vectordb.db_ingestion import ingest_file
from app.modules.configs.database import (
    update_ingested_status,
    get_channel_url,
    get_video_status
)
from app.modules.configs.db import get_db_manager
from app.config import TRANSCRIPT_DIR
from app.modules.configs.logging_config import get_logger
import os

# Configure logging
logger = get_logger(__name__)

# Status codes from database
STATUS_DOWNLOAD = 1      # Video needs to be downloaded
STATUS_TRANSCRIPTION = 2 # Video needs transcription
STATUS_INGESTION = 0     # Video needs vector database ingestion


def pipeline(channel_id: int, job_id: Optional[str] = None) -> Union[bool, None]:
    """
    Main pipeline function that processes videos based on their current status.
    
    Status workflow:
    1. STATUS_DOWNLOAD (1) -> Download audio -> STATUS_TRANSCRIPTION (2)
    2. STATUS_TRANSCRIPTION (2) -> Transcribe -> STATUS_INGESTION (0)
    3. STATUS_INGESTION (0) -> Ingest to vector DB -> Complete
    
    Args:
        channel_id: ID of the YouTube channel to process
        job_id: Optional job ID for progress tracking
        
    Returns:
        bool: True if processing completed successfully
        None: If no videos were processed
        False: If an error occurred
    """
    from app.modules.jobs.job_manager import job_manager
    
    try:
        # Get channel URL using new session management
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            channel_url = get_channel_url(session, channel_id)
        
        if not channel_url:
            logger.error(f"Could not get channel URL for channel ID: {channel_id}")
            if job_id:
                job_manager.update_progress(job_id, {"error": "Channel URL not found"})
            return False
        
        logger.info(f"Starting pipeline for channel ID: {channel_id}, URL: {channel_url}")
        if job_id:
            job_manager.update_progress(job_id, {
                "stage": "initializing",
                "channel_url": channel_url
            })
        
        # Get videos that need processing (download, transcription, or ingestion)
        videos_to_process = get_audios_efficient(channel_link=channel_url)
        
        if not videos_to_process:
            logger.info(f"No videos need processing for channel: {channel_url}")
            if job_id:
                job_manager.update_progress(job_id, {
                    "stage": "completed",
                    "message": "No videos to process"
                })
            return None
        
        logger.info(f"Found {len(videos_to_process)} videos that need processing")
        if job_id:
            job_manager.update_progress(job_id, {
                "stage": "processing",
                "total_videos": len(videos_to_process),
                "processed": 0,
                "success": 0,
                "errors": 0
            })
        
        # Process each video according to its status
        success_count = 0
        error_count = 0
        
        for idx, video_url in enumerate(videos_to_process, 1):
            try:
                if job_id:
                    job_manager.update_progress(job_id, {
                        "current_video": video_url,
                        "processed": idx,
                        "progress_percent": int((idx / len(videos_to_process)) * 100)
                    })
                
                # Process transcription first
                transcription_path = process_video_transcription(video_url)
                
                # Process ingestion if transcription was successful
                if transcription_path:
                    ingestion_success = process_video_ingestion(
                        transcription_path,
                        video_url,
                        channel_id,
                        channel_url,
                    )
                    if ingestion_success:
                        success_count += 1
                        logger.info(f"Successfully processed video: {video_url}")
                    else:
                        error_count += 1
                        logger.error(f"Ingestion failed for video: {video_url}")
                else:
                    error_count += 1
                    logger.error(f"Transcription failed for video: {video_url}")
                    
            except Exception as e:
                error_count += 1
                logger.error(f"Error processing video {video_url}: {str(e)}", exc_info=True)
                continue
        
        logger.info(f"Pipeline completed. Success: {success_count}, Errors: {error_count}")
        
        if job_id:
            job_manager.update_progress(job_id, {
                "stage": "completed",
                "success": success_count,
                "errors": error_count,
                "total": len(videos_to_process)
            })
        
        if error_count == 0:
            return True
        elif success_count > 0:
            return True  # Partial success
        else:
            return False
            
    except Exception as e:
        logger.error(f"Pipeline failed for channel {channel_id}: {str(e)}", exc_info=True)
        if job_id:
            job_manager.update_progress(job_id, {
                "stage": "failed",
                "error": str(e)
            })
        return False


def process_video_transcription(video_url: str) -> Optional[str]:
    """
    Process transcription for a video based on its current status.
    
    Args:
        video_url: URL of the video to process
        
    Returns:
        Transcription file path if successful, None otherwise
    """
    try:
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            current_status = get_video_status(session, video_url)
            
            if current_status == STATUS_DOWNLOAD:
                # Video needs transcription
                logger.info(f"Processing transcription for video: {video_url}")
                transcription_path = transcribe_video(video_url)
                if transcription_path:
                    update_ingested_status(session, video_url, STATUS_TRANSCRIPTION)
                    logger.info(f"Transcription completed for: {video_url}")
                    return transcription_path
                else:
                    logger.error(f"Transcription failed for video: {video_url}")
                    return None
            
            elif current_status == STATUS_TRANSCRIPTION:
                # Video already has transcription, skip
                logger.info(f"Video {video_url} already has transcription (status: {current_status})")
                return os.path.normpath(
                    os.path.join(TRANSCRIPT_DIR, video_url.split("=")[-1] + ".json")
                )
            
            else:
                # Video is complete or has unknown status
                logger.info(f"Video {video_url} has status {current_status}, skipping transcription")
                return os.path.normpath(
                    os.path.join(TRANSCRIPT_DIR, video_url.split("=")[-1] + ".json")
                )
        
    except Exception as e:
        logger.error(f"Error in process_video_transcription for {video_url}: {str(e)}", exc_info=True)
        return None


def process_video_ingestion(
    transcription_path: str,
    video_url: str,
    channel_id: int,
    channel_url: str,
) -> bool:
    """
    Process ingestion for a video based on its current status.
    
    Args:
        transcription_path: Path to transcription file
        video_url: URL of the video to process
        channel_id: Source channel ID
        channel_url: URL of the channel (for context)
        
    Returns:
        bool: True if ingestion was successful or not needed, False otherwise
    """
    try:
        db_manager = get_db_manager()
        with db_manager.session_scope() as session:
            current_status = get_video_status(session, video_url)
            
            if current_status == STATUS_TRANSCRIPTION:
                # Video needs ingestion
                logger.info(f"Processing ingestion for video: {video_url}")
                
                if transcription_path:
                    if ingest_file(transcription_path, channel_id, channel_url, video_url):
                        update_ingested_status(session, video_url, STATUS_INGESTION)  # Mark as complete
                        logger.info(f"Ingestion completed for video: {video_url}")
                        return True
                    else:
                        logger.error(f"Ingestion failed for video: {video_url}")
                        return False
                else:
                    logger.error(f"Could not get transcription path for video: {video_url}")
                    return False
            
            elif current_status == STATUS_INGESTION:
                # Video already ingested
                logger.info(f"Video is already ingested: {video_url}")
                return True
            
            else:
                # Unknown status, skip ingestion
                logger.warning(f"Video {video_url} has unknown status {current_status}, skipping ingestion")
                return False
        
    except Exception as e:
        logger.error(f"Error in process_video_ingestion for {video_url}: {str(e)}", exc_info=True)
        return False