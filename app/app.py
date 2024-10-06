import uvicorn
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
import logging
from modules.update_channel.pipeline import pipeline
from modules.chat.chatbot import Chatbot
from modules.configs.database import add_new_channel, get_db_session


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

logging.getLogger("watchfiles.main").setLevel(logging.ERROR)

app = FastAPI()

YOUTUBE_CHANNEL_LINK = "https://www.youtube.com/c/BBCNews/videos"
chatbot: Chatbot = None


@app.get("/")
async def root():
    return {"message": "API is running"}


@app.get("/update_channel/")
async def update_channel():
    try:
        status = pipeline()
        if status is None:
            return JSONResponse(
                content={
                    "status": "Success",
                    "message": "Channel is already updated",
                },
                status_code=200,
            )
        if status:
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
        raise HTTPException(status_code=500, detail="Internal Server Error")


@app.post("/load_channel")
async def query(channel: Literal["BBCNews"] = "BBCNews"):
    try:
        global chatbot
        chatbot = Chatbot(channel)
        return JSONResponse(content={"status": "Success"}, status_code=200)
    except Exception as e:
        print(e)
        return HTTPException(detail=f"error: {str(e)}", status_code=500)


@app.post("/chat")
async def query(query: str):
    try:
        answer = chatbot.chat(input_query=query)
        return JSONResponse(content={"response": answer}, status_code=200)
    except Exception as e:
        print(e)
        return HTTPException(detail=f"error: {str(e)}", status_code=500)


@app.post("/addChannel")
async def query(channelUrl : str):
    try:
        response = 0
        for session in get_db_session():
            response = add_new_channel(session, channelUrl)
            print(response)
        if(response==1):
            return JSONResponse(
                content={
                    "status": "Success",
                    "message": "Channel added",
                },
                status_code=200,
            )
        elif(response==0):
            return JSONResponse(
                content={
                    "status": "Incorrect URL",
                    "message": "Incorrect URL",
                },
                status_code=200,
            )
        elif(response==2):
            return JSONResponse(
                content={
                    "status": "Channel already present",
                    "message": "Channel already present",
                },
                status_code=200,
            )
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail="Internal Server Error")

if __name__ == "__main__":
    uvicorn.run("app:app", host="localhost", port=8000, reload=True)
