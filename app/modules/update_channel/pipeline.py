from typing import Union
from modules.update_channel.yt_audio import get_audios
from modules.update_channel.yt_transcription import transcribe_video
from modules.vectordb.db_ingestion import ingest_file
from modules.configs.database import get_db_session, update_ingested_status

YOUTUBE_CHANNEL_LINK = "https://www.youtube.com/c/BBCNews/videos"


def pipeline() -> Union[bool, None]:
    ingested_videos_urls = get_audios(channel_link=YOUTUBE_CHANNEL_LINK)
    for url in ingested_videos_urls:
        try:
            path = transcribe_video(url)
            if path is not None:
                if ingest_file(path):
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
