from faster_whisper import WhisperModel
import logging
import os
from config import TRANSCRIPT_DIR, AUDIO_DIR
from modules.configs.database import (
    get_db_session,
    get_title_by_url,
    update_ingested_status,
)

logging.basicConfig(
    filename="./app/logs/myapp.log",
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


def transcribe_video(video_url: str) -> str:

    model_size = "tiny"
    model = WhisperModel(model_size, device="cpu", compute_type="int8")

    for session in get_db_session():
        try:
            video_title = get_title_by_url(session, url=video_url)
        except Exception as e:
            logging.error(
                f"Exception getting video title from database of video: {video_url}"
            )
            return None

    filename = video_title + ".mp4"
    mp4_path = os.path.normpath(os.path.join(AUDIO_DIR, filename))

    print(mp4_path)
    if not os.path.exists(mp4_path):
        logging.error(f"MP4 path not exists: {mp4_path}")
        return None
    print("mp4 path exists")
    text_output_path = os.path.normpath(
        os.path.join(TRANSCRIPT_DIR, os.path.splitext(filename)[0] + ".txt")
    )

    print(text_output_path)
    try:
        segments, info = model.transcribe(mp4_path, beam_size=5)
        with open(text_output_path, "w", encoding="utf-8") as f:
            # f.write(
            #     "Detected language: %s (Probability: %f)\n\n"
            #     % (info.language, info.language_probability)
            # )
            for segment in segments:
                f.write(segment.text)
    except Exception as e:
        print(f"Error while transcripting {filename}")
        logging.error(f"Error on {filename} transcription - Error: {e.__str__()}")
        return None
    for session in get_db_session():
        update_ingested_status(session, video_url, 2)
    logging.info(f"Transcription of {filename} saved to: {text_output_path}")
    return text_output_path
