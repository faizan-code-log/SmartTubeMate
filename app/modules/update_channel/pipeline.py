from typing import Union, List
from app.modules.update_channel.yt_audio import get_audios_efficient
from app.modules.update_channel.yt_transcription import transcribe_video
from app.modules.vectordb.db_ingestion import ingest_file
from app.modules.configs.database import (
    get_db_session,
    update_ingested_status,
    get_channel_url,
    get_video_status
)
from app.config import TRANSCRIPT_DIR
import logging
import os

# Configure logging
logging.basicConfig(
    filename="./app/logs/pipeline.log",
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

# Status codes from database
STATUS_DOWNLOAD = 1      # Video needs to be downloaded
STATUS_TRANSCRIPTION = 2 # Video needs transcription
STATUS_INGESTION = 0     # Video needs vector database ingestion


def pipeline(channel_id: int) -> Union[bool, None]:
    """
    Main pipeline function that processes videos based on their current status.
    
    Status workflow:
    1. STATUS_DOWNLOAD (1) -> Download audio -> STATUS_TRANSCRIPTION (2)
    2. STATUS_TRANSCRIPTION (2) -> Transcribe -> STATUS_INGESTION (0)
    3. STATUS_INGESTION (0) -> Ingest to vector DB -> Complete
    
    Args:
        channel_id: ID of the YouTube channel to process
        
    Returns:
        bool: True if processing completed successfully
        None: If no videos were processed
        False: If an error occurred
    """
    try:
        # Get channel URL
        channel_url = None
        for session in get_db_session():
            channel_url = get_channel_url(session, channel_id)
        
        if not channel_url:
            logging.error(f"Could not get channel URL for channel ID: {channel_id}")
            return False
        
        logging.info(f"Starting pipeline for channel ID: {channel_id}, URL: {channel_url}")
        
        # Get videos that need processing (download, transcription, or ingestion)
        videos_to_process = get_audios_efficient(channel_link=channel_url)
        
        if not videos_to_process:
            logging.info(f"No videos need processing for channel: {channel_url}")
            return None
        
        logging.info(f"Found {len(videos_to_process)} videos that need processing")
        
        # Process each video according to its status
        success_count = 0
        error_count = 0
        
        for video_url in videos_to_process:
            try:
                # Process transcription first
                transcription_path = process_video_transcription(video_url)
                
                # Process ingestion if transcription was successful
                if transcription_path:
                    ingestion_success = process_video_ingestion(transcription_path, video_url, channel_url)
                    if ingestion_success:
                        success_count += 1
                        logging.info(f"Successfully processed video: {video_url}")
                    else:
                        error_count += 1
                        logging.error(f"Ingestion failed for video: {video_url}")
                else:
                    error_count += 1
                    logging.error(f"Transcription failed for video: {video_url}")
                    
            except Exception as e:
                error_count += 1
                logging.error(f"Error processing video {video_url}: {str(e)}")
                continue
        
        logging.info(f"Pipeline completed. Success: {success_count}, Errors: {error_count}")
        
        if error_count == 0:
            return True
        elif success_count > 0:
            return True  # Partial success
        else:
            return False
            
    except Exception as e:
        logging.error(f"Pipeline failed for channel {channel_id}: {str(e)}")
        return False


def process_video_transcription(video_url: str):
    """
    Process transcription for a video based on its current status.
    
    Args:
        video_url: URL of the video to process
        
    Returns:
        bool: True if transcription was successful or not needed, False otherwise
    """
    try:
        for session in get_db_session():
            try:
                current_status = get_video_status(session, video_url)
                
                if current_status == STATUS_DOWNLOAD:
                    # Video needs transcription
                    logging.info(f"Processing transcription for video: {video_url}")
                    transcription_path = transcribe_video(video_url)
                    if transcription_path:
                        update_ingested_status(session, video_url, STATUS_TRANSCRIPTION)
                        logging.info(f"Transcription completed for: {video_url}")
                        return transcription_path
                    else:
                        logging.error(f"Transcription failed for video: {video_url}")
                        return None
                
                elif current_status == STATUS_TRANSCRIPTION:
                    # Video already has transcription, skip
                    logging.info(f"Video {video_url} already has transcription (status: {current_status})")
                    return os.path.normpath(
                        os.path.join(TRANSCRIPT_DIR, video_url.split("=")[-1] + ".json")
                    )
                
                else:
                    # Video is complete or has unknown status
                    logging.info(f"Video {video_url} has status {current_status}, skipping transcription")
                    return os.path.normpath(
                        os.path.join(TRANSCRIPT_DIR, video_url.split("=")[-1] + ".json")
                    )
                    
            except Exception as e:
                logging.error(f"Error processing transcription for video {video_url} in session: {str(e)}")
                session.rollback()
                return None
            break  # Break after first successful session
        
        return None
        
    except Exception as e:
        logging.error(f"Error in process_video_transcription for {video_url}: {str(e)}")
        return False


def process_video_ingestion(transcription_path: str, video_url: str, channel_url: str) -> bool:
    """
    Process ingestion for a video based on its current status.
    
    Args:
        video_url: URL of the video to process
        channel_url: URL of the channel (for context)
        
    Returns:
        bool: True if ingestion was successful or not needed, False otherwise
    """
    try:
        for session in get_db_session():
            try:
                current_status = get_video_status(session, video_url)
                
                if current_status == STATUS_TRANSCRIPTION:
                    # Video needs ingestion
                    logging.info(f"Processing ingestion for video: {video_url}")
                    
                    if transcription_path:
                        if ingest_file(transcription_path, channel_url, video_url):
                            update_ingested_status(session, video_url, STATUS_INGESTION)  # Mark as complete
                            logging.info(f"Ingestion completed for video: {video_url}")
                            return True
                        else:
                            logging.error(f"Ingestion failed for video: {video_url}")
                            return False
                    else:
                        logging.error(f"Could not get transcription path for video: {video_url}")
                        return False
                
                elif current_status == STATUS_INGESTION:
                    # Video needs ingestion (status 0)
                    logging.info(f"Video is already Ingested: {video_url}")
                    return True
                
                else:
                    # Unknown status, skip ingestion
                    logging.warning(f"Video {video_url} has unknown status {current_status}, skipping ingestion")
                    return False
                    
            except Exception as e:
                logging.error(f"Error processing ingestion for video {video_url} in session: {str(e)}")
                session.rollback()
                return False
            break  # Break after first successful session
        
        return False
        
    except Exception as e:
        logging.error(f"Error in process_video_ingestion for {video_url}: {str(e)}")
        return False