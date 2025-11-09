import debugpy
debugpy.listen(("0.0.0.0", 5678))
print("🔍 Waiting for debugger attach...")
import uvicorn
import logging
import datetime
from typing import Literal, Tuple, List
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from app.modules.update_channel.pipeline import pipeline
from app.modules.chat.chatbot import Chatbot
from app.modules.chat.utils import add_message_text, add_chat, update_chat_label_display
from app.modules.update_channel.yt_channel import (
    add_channel,
    get_all_channels,
    get_all_chats,
    get_conversation,
)
from app.modules.utils import stringify_searched_docs, pretty_print_docs
from app.utils import get_llm_response
from fastapi.middleware.cors import CORSMiddleware
from fastapi import WebSocket, WebSocketDisconnect


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

logging.getLogger("watchfiles.main").setLevel(logging.ERROR)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Or specify the origin where your frontend is hosted
    allow_credentials=True,
    allow_methods=["*"],  # Allow all methods like POST, GET, etc.
    allow_headers=["*"],  # Allow all headers
)

YOUTUBE_CHANNEL_LINK = "https://www.youtube.com/c/BBCNews/videos"
chatbot: Chatbot = None
conversation: List = None


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.post("/add_channel")
async def addChannel(channel_url: str):
    print("URL got: " + channel_url)
    try:
        response = add_channel(channel_url)
        if type(response) is tuple:
            if len(response) > 0:
                print("channel added")
                return JSONResponse(
                    content={
                        "status": "success",
                        "message": "Channel added successfully",
                        "Channel": {
                            "id": response[0],
                            "channel_name": response[1],
                            "channel_url": channel_url,
                            "channel_profile_img": response[2],
                        },
                    },
                    status_code=200,
                )
            else:
                print("channel already added")
                return JSONResponse(
                    content={
                        "status": "success",
                        "message": "Channel already present",
                    },
                    status_code=200,
                )
        else:
            print("incorrect URL")
            return JSONResponse(
                content={
                    "status": "error",
                    "message": "Incorrect channel URL",
                },
                status_code=404,
            )

    except Exception as e:
        print(e)
        print("Error")
        raise HTTPException(status_code=500, detail="Internal Server Error")


@app.get("/load_channels")
async def listChannels():
    try:
        channels = get_all_channels()
        return JSONResponse(
            content={
                "status": "success",
                "Channels": channels,
            },
            status_code=200,
        )
    except Exception as e:
        print(e)
        return HTTPException(detail=f"Internal Server Error: {str(e)}", status_code=500)


@app.get("/channels/{channel_id}/update_channel")
async def update_channel(channel_id: int):
    try:
        status = pipeline(channel_id)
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
async def loadChannel(channel_id: int):
    try:
        global chatbot
        chatbot = Chatbot(channel_id)
        return JSONResponse(content={"status": "success"}, status_code=200)
    except Exception as e:
        print(e)
        return HTTPException(detail="Failed to load channel", status_code=500)


@app.get("/channels/{channel_id}/chats")
async def listChats(channel_id: int):
    try:
        chats = get_all_chats(channel_id)
        return JSONResponse(
            content={
                "status": "success",
                "Chats": chats,
            },
            status_code=200,
        )
    except Exception as e:
        print(e)
        return HTTPException(detail=f"Internal Server Error: {str(e)}", status_code=500)


@app.post("/channels/{channel_id}/add_chat")
async def addChat(channel_id: int):
    try:
        id = add_chat(channel_id)
        if id:
            return JSONResponse(
                content={
                    "status": "success",
                    "message": "New Chat Created Successfully",
                    "channel_id": channel_id,
                    "chat_id": id,
                },
                status_code=200,
            )
        else:
            return JSONResponse(
                content={
                    "status": "error",
                    "message": "Unable to add new chat",
                },
                status_code=404,
            )
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail="Internal Server Error")


@app.get("/channel/{channel_id}/chat/{chat_id}")
async def getConversation(channel_id: int, chat_id: int):
    try:
        global conversation
        conversation = get_conversation(channel_id, chat_id)
        return JSONResponse(
            content={
                "status": "success",
                "conversation": conversation,
            },
            status_code=200,
        )
    except Exception as e:
        print(e)
        return HTTPException(detail=f"Internal Server Error: {str(e)}", status_code=500)


# @app.post("/channels/{channel_id}/chats/{chat_id}/query")
# async def chat(query: str, channel_id: int, chat_id: int):
#     try:
#         messages = get_conversation(channel_id, chat_id)
#         add_message_text(channel_id, chat_id, query, 1)
#         answer, docs_metadata = chatbot.chat(input_query=query)
#         add_message_text(channel_id, chat_id, answer, 2)
#         if messages is None or messages == [] or messages == [None]:
#             label = get_llm_response(query)
#             update_chat_label_display(channel_id, chat_id, label)

#         return JSONResponse(
#             content={"response": answer, "metadata": docs_metadata}, status_code=200
#         )
#     except Exception as e:
#         print(e)
#         return HTTPException(detail=f"error: {str(e)}", status_code=500)


@app.websocket("/ws/chat/{channel_id}/{chat_id}")
async def websocket_endpoint(websocket: WebSocket, channel_id: int, chat_id: int):

    await websocket.accept()
    try:
        while True:
            print("Recieving text for input...")
            data = await websocket.receive_text()
            query = data
            answer = ""

            # Start generating the response in chunks
            docs = chatbot.get_ordered_docs(query)
            docs_str = stringify_searched_docs(docs)
            docs_metadata = [doc.metadata for doc in docs]
            print(docs_str)
            # Send documents metadata first as JSON to the WebSocket client
            await websocket.send_json(
                {
                    "status": "success",
                    "metadata": docs_metadata,
                }
            )
            # Start sending the streaming response to the client
            async for chunk in chatbot.chain.astream(
                {
                    "date": datetime.datetime.today().strftime('%Y-%m-%d'),
                    "context": docs_str,
                    "query": query
                }
            ):  
                for char in chunk:
                    # Send each chunk to the WebSocket client
                    answer += char
                    await websocket.send_text(char)

            await websocket.send_text("[End of Response]")

            try:
                print("Storing the query, response in db...")
                add_message_text(channel_id, chat_id, query, 1)
                add_message_text(channel_id, chat_id, answer, 2, docs_metadata)
                if conversation is None or conversation == [] or conversation == [None]:
                    label = get_llm_response(query)
                    update_chat_label_display(channel_id, chat_id, label)
            except Exception as e:
                print("Error in saving the response: " + e.__str__())
                break

            print("Connection Closed..")

    except WebSocketDisconnect:
        print(f"Client disconnected from {channel_id}/{chat_id}")
        logger.info(f"Client disconnected from {channel_id}/{chat_id}")
    except Exception as e:
        print(f"Error in querying {channel_id}/{chat_id}: ", e.__str__())
        logger.info(f"Error in querying {channel_id}/{chat_id}: ", e.__str__())
    finally:
        await websocket.close()


# if __name__ == "__main__":
#     uvicorn.run("app:app", host="localhost", port=8000)
