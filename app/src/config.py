from dotenv import load_dotenv
import os
load_dotenv(dotenv_path='../.env', override=True)

# YOUTUBE_CHANNEL_LINK = os.getenv("YOUTUBE_CHANNEL_LINK")
# TRANSCRIPT_DIR = os.getenv("TRANSCRIPT_DIR")
# AUDIO_DIR = os.getenv("AUDIO_DIR")
TRANSCRIPT_DIR = 'E:/Learning_local/LLMs/BBCNews-chatbot/app/transcriptions'
AUDIO_DIR = 'E:/Learning_local/LLMs/BBCNews-chatbot/app/yt_audios'

dbConnection = {
    'DB_HOST' : os.getenv("DB_HOST"),
    'DB_NAME' : os.getenv("DB_NAME"),
    'DB_PASSWORD' : os.getenv("DB_PASSWORD"),
    'DB_PORT' : os.getenv("DB_PORT"),
    'DB_SCHEMA' : os.getenv("DB_SCHEMA"),
    'DB_USER' : os.getenv("DB_USER")
}

