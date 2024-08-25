from faster_whisper import WhisperModel

# from fastapi import FastAPI
from pytube import Channel, YouTube
from ..config import YOUTUBE_CHANNEL_LINK, TRANSCRIPT_DIR, AUDIO_DIR
import logging
import os

logger = logging.getLogger(__name__)
logging.basicConfig(filename="../logs/myapp.log", level=logging.INFO)


def getAudios(channel_link: str, n_videos=2):
    chanel_obj = Channel(channel_link)
    channel_videos_obj = Channel("https://www.youtube.com/c/BBCNews/videos")
    logger(f"Downloading videos from: {chanel_obj.channel_name}")

    # Getting URLs of Youtube Video and downloading their audios
    # TODO -- only pick those videos that knowledge base don't have
    for video_url in channel_videos_obj.video_urls[:n_videos]:
        try:
            logger(f"Downloading audio from url: {video_url}")
            # yt = YouTube(url=video_url)
            # # To download video
            # # yt.streams.filter(progressive=True, file_extension='mp4').order_by('resolution').desc().first().download()
            # # To download audio
            # yt.streams.filter(only_audio=True, progressive=True, file_extension='mp3').first().download()
            video = YouTube(video_url)
            stream = video.streams.filter(only_audio=True).first()
            stream.download(output_path=AUDIO_DIR, filename=f"{video_url}.mp4")
            logger(f"Audio downloaded")

        except Exception as e:
            logger(f"Failed to download from {video_url}: {e}")


def doTranscription():
    # model_size = "tiny"
    # # # Run on GPU with FP16
    # # model = WhisperModel(model_size, device="cuda", compute_type="float16")
    # # # or run on GPU with INT8
    # # # model = WhisperModel(model_size, device="cuda", compute_type="int8_float16")
    # # or run on CPU with INT8
    # model = WhisperModel(model_size, device="cpu", compute_type="int8")
    # segments, info = model.transcribe("physicsworks.wav", beam_size=5)
    # print("Detected language '%s' with probability %f" % (info.language, info.language_probability))
    # for segment in segments:
    #     print("[%.2fs -> %.2fs] %s" % (segment.start, segment.end, segment.text))

    # Initialize Whisper model
    model_size = "tiny"
    model = WhisperModel(model_size, device="cpu", compute_type="int8")

    for filename in os.listdir(AUDIO_DIR):
        if filename.endswith(".mp4"):
            mp4_path = os.path.join(AUDIO_DIR, filename)
            text_output_path = os.path.join(
                TRANSCRIPT_DIR, os.path.splitext(filename)[0] + ".txt"
            )

            # Transcription
            segments, info = model.transcribe(mp4_path, beam_size=5)

            with open(text_output_path, "w", encoding="utf-8") as f:
                # f.write(
                #     "Detected language: %s (Probability: %f)\n\n"
                #     % (info.language, info.language_probability)
                # )
                for segment in segments:
                    f.write(segment.text)

            logger(f"Transcription saved to: {text_output_path}")


if __name__ == "__main__":
    # Ensure the output and temp directories exist
    os.makedirs(TRANSCRIPT_DIR, exist_ok=True)
    os.makedirs(AUDIO_DIR, exist_ok=True)
    getAudios(YOUTUBE_CHANNEL_LINK)
    doTranscription()
