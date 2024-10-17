from typing import Union
from modules.update_channel.yt_audio import get_audios
from modules.update_channel.yt_transcription import transcribe_video
from modules.vectordb.db_ingestion import ingest_file
from modules.configs.database import (
    get_db_session,
    update_ingested_status,
    get_channel_url,
)

# YOUTUBE_CHANNEL_LINK = "https://www.youtube.com/c/BBCNews/videos"


def pipeline(channel_id: int) -> Union[bool, None]:
    channel_url = None
    for session in get_db_session():
        channel_url = get_channel_url(session, channel_id)
    ingested_videos_urls = get_audios(channel_link=channel_url)
    for url in ingested_videos_urls:
        try:
            path = transcribe_video(url)
            if path is not None:
                if ingest_file(path, channel_url, url):
                    for session in get_db_session():
                        update_ingested_status(session, url, 0)
                else:
                    raise Exception("Issue in Data Ingestion")
            else:
                raise Exception("Issue in video transcription")
        except Exception as e:
            print(f"Error processing video: {url} - {e.__str__()}")
            return False
    if len(ingested_videos_urls) == 0:
        return None
    return True
