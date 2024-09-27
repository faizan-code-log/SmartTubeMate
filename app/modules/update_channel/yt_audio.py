from pytube import Channel, YouTube
import logging
from datetime import date
from config import AUDIO_DIR
from modules.utils import sanitize_filename
from modules.configs.database import (
    get_db_session,
    video_exists,
    add_ingested,
)

logging.basicConfig(
    filename="./app/logs/myapp.log",
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

def get_audios(channel_link: str, n_videos=2) -> list[str]:
    ingested_videos_url = []
    chanel_obj = Channel(channel_link)
    channel_videos_obj = Channel("https://www.youtube.com/c/BBCNews/videos")
    logging.info(f"Downloading videos from: {chanel_obj.channel_name}")
    logging.info(
        "Number of videos : " + str(len(channel_videos_obj.video_urls[:n_videos]))
    )

    try:
        for video_url in channel_videos_obj.video_urls[:n_videos]:
            try:
                logging.info(f"Downloading audio from url: {video_url}")
                for session in get_db_session():
                    print(f"Processing video url : {video_url}")
                    if not video_exists(session, str(video_url)):
                        video = YouTube(video_url)
                        video_title = sanitize_filename(video.title)
                        stream = video.streams.filter(only_audio=True).first()
                        stream.download(
                            output_path=AUDIO_DIR,
                            filename=video_title + ".mp4"
                        )  # , filename=f"{video_url}.mp4")
                        print("video downloaded")
                        print(
                            f"Video title : {video.title}, video_url : {video_url}, upload_Date : {video.publish_date}, insert_Date : {date.today()}, status : 1"
                        )
                        _ = add_ingested(
                            session,
                            video_title,
                            video_url,
                            video.publish_date,
                            date.today(),
                            1,
                        )
                        ingested_videos_url.append(video_url)
                        print(f"Downloaded video: {video_url}")
                        logging.info(f"Downloaded video: {video_url}")
                    else:
                        logging.info(f"Video already added with url : {video_url}")
                        print(f"Video already added with url : {video_url}")
            except Exception as e:
                print(f"Error {e.__str__()}")
                logging.error(f"Failed to download from {video_url}: {e.__str__()}")
    except Exception as e:
        print(f"No videos available for {chanel_obj.channel_name} channel")
        logging.error(f"No videos available for {chanel_obj.channel_name} channel")

    return ingested_videos_url