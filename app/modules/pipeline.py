from faster_whisper import WhisperModel
from pytube import Channel, YouTube
from app.src.config import TRANSCRIPT_DIR, AUDIO_DIR
import logging
import os
from datetime import date
from app.modules.database import *

# logger = logging.getLogger(__name__)
# logging.basicConfig(filename="../logs/myapp.log", level=logging.INFO)

class Pipeline:
    session = get_db_session()
    def __init__(self):
        print("In pipeline constructor")

    def getAudios(self,channel_link: str, n_videos=2) -> list[str]:
        ingested_videos_url = []
        chanel_obj = Channel(channel_link)
        channel_videos_obj = Channel("https://www.youtube.com/c/BBCNews/videos")
        # logger(f"Downloading videos from: {chanel_obj.channel_name}")

        # Getting URLs of Youtube Video and downloading their audios
        # TODO -- only pick those videos that knowledge base don't have
        
        for video_url in channel_videos_obj.video_urls[:n_videos]:
            try:
                # logger(f"Downloading audio from url: {video_url}")
                # yt = YouTube(url=video_url)
                # # To download video
                # # yt.streams.filter(progressive=True, file_extension='mp4').order_by('resolution').desc().first().download()
                # # To download audio
                # yt.streams.filter(only_audio=True, progressive=True, file_extension='mp3').first().download()
                
                # logger(f"Audio downloaded")
                for session in get_db_session():
                    print(f"Processing video url : {video_url}")
                    if not video_exists(session, str(video_url)):
                        video = YouTube(video_url)
                        stream = video.streams.filter(only_audio=True).first()
                        stream.download(output_path=AUDIO_DIR)#, filename=f"{video_url}.mp4")
                        print("video downloaded")
                        print(f"Video title : {video.title}, video_url : {video_url}, upload_Date : {video.publish_date}, insert_Date : {date.today()}, status : 1")
                        id = add_ingested(session, video.title, video_url, video.publish_date, date.today(), 1)        #In progress
                        print(f"Video with Id {id} downloaded")
                        ingested_videos_url.append(video_url)
                    else:
                        print(f"Video already exist with url : {video_url}")
            except Exception as e:
                print(f"Error {e}")
                # logger(f"Failed to download from {video_url}: {e}")

        return ingested_videos_url

    def doTranscription(self, video_url: str) -> bool:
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

        for session in get_db_session():
            try:
                video_title = get_title_by_url(session, url=video_url)
            except Exception as e:
                print(e)
                return False
        
        filename = video_title + ".mp4"
        filename = filename.replace(" |", "")
        mp4_path = os.path.join(AUDIO_DIR, filename)
        print(mp4_path)
        if os.path.exists(mp4_path):
            print("mp4 path exists")
            text_output_path = os.path.join(
                TRANSCRIPT_DIR, os.path.splitext(filename)[0] + ".txt"
            )

            # Transcription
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
                print("Error while transcripting")
                return False
            # logger(f"Transcription saved to: {text_output_path}")

            for session in get_db_session():
                if not update_ingested_status(session, video_url, 0):  # 0 means ingested
                    print("Error while updating status")
                else:
                    return True
        return False