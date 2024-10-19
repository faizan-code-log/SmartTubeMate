from pytube import Channel
from pytubefix import YouTube
from pytubefix.cli import on_progress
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

from pytube.innertube import _default_clients
from pytube.exceptions import RegexMatchError
from pytube import cipher
import re

# _default_clients["ANDROID"]["context"]["client"]["clientVersion"] = "19.08.35"
# _default_clients["IOS"]["context"]["client"]["clientVersion"] = "19.08.35"
# _default_clients["ANDROID_EMBED"]["context"]["client"]["clientVersion"] = "19.08.35"
# _default_clients["IOS_EMBED"]["context"]["client"]["clientVersion"] = "19.08.35"
# _default_clients["IOS_MUSIC"]["context"]["client"]["clientVersion"] = "6.41"
# _default_clients["ANDROID_MUSIC"] = _default_clients["ANDROID_CREATOR"]



# def get_throttling_function_name(js: str) -> str:
#     """Extract the name of the function that computes the throttling parameter.

#     :param str js:
#         The contents of the base.js asset file.
#     :rtype: str
#     :returns:
#         The name of the function used to compute the throttling parameter.
#     """
#     function_patterns = [
#         r'a\.[a-zA-Z]\s*&&\s*\([a-z]\s*=\s*a\.get\("n"\)\)\s*&&\s*'
#         r'\([a-z]\s*=\s*([a-zA-Z0-9$]+)(\[\d+\])?\([a-z]\)',
#         r'\([a-z]\s*=\s*([a-zA-Z0-9$]+)(\[\d+\])\([a-z]\)',
#     ]
#     #logger.debug('Finding throttling function name')
#     for pattern in function_patterns:
#         regex = re.compile(pattern)
#         function_match = regex.search(js)
#         if function_match:
#             #logger.debug("finished regex search, matched: %s", pattern)
#             if len(function_match.groups()) == 1:
#                 return function_match.group(1)
#             idx = function_match.group(2)
#             if idx:
#                 idx = idx.strip("[]")
#                 array = re.search(
#                     r'var {nfunc}\s*=\s*(\[.+?\]);'.format(
#                         nfunc=re.escape(function_match.group(1))),
#                     js
#                 )
#                 if array:
#                     array = array.group(1).strip("[]").split(",")
#                     array = [x.strip() for x in array]
#                     return array[int(idx)]

#     raise RegexMatchError(
#         caller="get_throttling_function_name", pattern="multiple"
#     )

# cipher.get_throttling_function_name = get_throttling_function_name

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
                        video = YouTube(video_url, on_progress_callback=on_progress)
                        # video_title = sanitize_filename(video.title)
                        video_id = video_url.split("=")[-1]
                        stream = video.streams.filter(only_audio=True).first()
                        stream.download(
                            output_path=AUDIO_DIR,
                            filename=video_id + ".mp4",
                        )  # , filename=f"{video_url}.mp4")
                        print("video downloaded")
                        print(
                            f"Video title : {video.title}, video_url : {video_url}, upload_Date : {video.publish_date}, insert_Date : {date.today()}, status : 1"
                        )
                        _ = add_ingested(
                            session,
                            video.title,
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
