from fileinput import filename
from faster_whisper import WhisperModel
import logging
import os
import json
from typing import Any, Dict
from collections.abc import Iterable
from app.config import TRANSCRIPT_DIR, AUDIO_DIR
from app.modules.configs.database import (
    get_db_session,
    get_title_by_url,
    update_ingested_status,
    get_publish_date,
)

logging.basicConfig(
    filename="./app/logs/myapp.log",
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


def aggregateSegments(segments: Iterable, file_content: Dict[str, Any], duration: float):
    buffer = ""
    start_time = None

    for segment in segments:
        if start_time is None:
            start_time = segment.start

        buffer += segment.text

        if len(buffer.split()) >= 200:
            file_content["content"].append(
                {"text": buffer.strip(), "start": start_time, "end": segment.end}
            )
            buffer = ""
            start_time = None

    if buffer:
        file_content["content"].append(
            {"text": buffer.strip(), "start": start_time, "end": duration}
        )


def transcribe_video(video_url: str) -> str:
    file_content = {"url": video_url, "content": []}
    model_size = "tiny"
    model = WhisperModel(model_size, device="cpu", compute_type="int8")

    for session in get_db_session():
        try:
            upload_date = get_publish_date(session=session, url=video_url)
            video_title = get_title_by_url(session, url=video_url)
            file_content["title"] = video_title
            file_content["upload_date"] = upload_date.strftime("%Y-%m-%d")
        except Exception as e:
            logging.error(
                f"Exception getting video title from database of video: {video_url}"
            )
            return None


    video_id = video_url.split("=")[-1]
    # List of possible audio/video extensions to check
    possible_exts = ["mp4", "m4a", "webm", "mp3", "wav", "aac", "ogg", "flac"]
    found_path = None
    filename = None

    for ext in possible_exts:
        candidate_path = os.path.normpath(os.path.join(AUDIO_DIR, f"{video_id}.{ext}"))
        if os.path.exists(candidate_path):
            found_path = candidate_path
            filename = f"{video_id}.{ext}"
            break
    
    if not os.path.exists(found_path):
        logging.error(f"Audio file path not exists: {found_path}")
        return None

    print(found_path)

    print("path exists: "+found_path)
    text_output_path = os.path.normpath(
        os.path.join(TRANSCRIPT_DIR, os.path.splitext(filename)[0] + ".json")
    )

    print(text_output_path)
    try:
        segments, info = model.transcribe(found_path, beam_size=5) 
        aggregateSegments(segments, file_content, info.duration)
        with open(text_output_path, "w", encoding="utf-8") as f:
            json.dump(file_content, f)

    except Exception as e:
        print(f"Error while transcripting {filename}")
        logging.error(f"Error on {filename} transcription - Error: {e.__str__()}")
        return None

    logging.info(f"Transcription of {filename} saved to: {text_output_path}")
    return text_output_path
