from dotenv import load_dotenv
import os

load_dotenv(override=True)

YOUTUBE_CHANNEL_LINK = (
    os.getenv("YOUTUBE_CHANNEL_LINK") or "https://www.youtube.com/c/BBCNews"
)
TRANSCRIPT_DIR = os.getenv("TRANSCRIPT_DIR") or "./app/transcriptions"
AUDIO_DIR = os.getenv("AUDIO_DIR") or "./app/yt_audios"


dbConnection = {
    "DB_PASSWORD": os.getenv("DB_PASSWORD") or "12345678",
    "DB_HOST": os.getenv("DB_HOST") or "localhost",
    "DB_NAME": os.getenv("DB_NAME") or "newsdb",
    "DB_PORT": os.getenv("DB_PORT") or "5432",
    "DB_SCHEMA": os.getenv("DB_SCHEMA") or "public",
    "DB_USER": os.getenv("DB_USER") or "postgres",
}
VECTOR_DB_DIR = os.getenv("VECTOR_DB_DIR") or "./app/database"
VECTOR_DB_COLLECTION = os.getenv("VECTOR_DB_COLLECTION") or "smarttubemate_global"
VECTOR_DB_ENABLE_PER_CHANNEL = (
    (os.getenv("VECTOR_DB_ENABLE_PER_CHANNEL") or "true").lower() == "true"
)

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

CHANNEL_NAME = os.getenv("CHANNEL_NAME") or "BBCNews"
