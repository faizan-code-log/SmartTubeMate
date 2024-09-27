import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
import logging
from modules.update_channel.pipeline import pipeline

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

logging.getLogger("watchfiles.main").setLevel(logging.ERROR)

app = FastAPI()

YOUTUBE_CHANNEL_LINK = "https://www.youtube.com/c/BBCNews/videos"


@app.get("/")
async def root():
    return {"message": "API is running"}


@app.get("/update_channel/")
async def update_channel():
    try:
        if pipeline():
            return JSONResponse(
                content={
                    "status": "Success",
                    "message": "Channel updated successfully",
                },
                status_code=200,
            )
        else:
            raise HTTPException(status_code=500, detail="Failed to update the channel")
    except Exception as e:
        logger.error(f"An error occurred while running the pipeline: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal Server Error")


if __name__ == "__main__":
    uvicorn.run("app:app", host="localhost", port=8000, reload=True)
