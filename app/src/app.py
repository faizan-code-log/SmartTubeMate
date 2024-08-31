# execute as from BBCNEWS-CHATBOT   -->     python -m app.src.app
# TRANSCRIPT_DIR = 'E:/Learning_local/LLMs/BBCNews-chatbot/app/transcriptions'
# AUDIO_DIR = 'E:/Learning_local/LLMs/BBCNews-chatbot/app/yt_audios'
YOUTUBE_CHANNEL_LINK = 'https://www.youtube.com/c/BBCNews'
# # Ensure the output and temp directories exist
# os.makedirs(TRANSCRIPT_DIR, exist_ok=True)
# os.makedirs(AUDIO_DIR, exist_ok=True)

from typing import Literal, Optional
import uvicorn
from fastapi import Depends
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from app.modules.pipeline import Pipeline
import os
from app.src.config import TRANSCRIPT_DIR, AUDIO_DIR

from app.modules.database import (
    Ingested,
    Status,
    add_ingested,
    add_status,
    Session
)

app = FastAPI()

@app.get("/")
async def root():
    return "Root API"

@app.get("/execute_pipeline/")
async def pipeline():
    p = Pipeline()
    try:
        ingested_videos_url = p.getAudios(channel_link=YOUTUBE_CHANNEL_LINK)
    except Exception as e:
        print("Error occurred while getting audios, Error :" + e)
        return f"Error occurred while getting audios, Error : {e}"

    for url in ingested_videos_url:
        try:
            p.doTranscription(url)
        except:
            print(f"Error while transcripting video with url : {url}")

    return "Pipeline executed"


if __name__ == "__main__":
    uvicorn.run("app.src.app:app", host="localhost", port=8000, reload=True)