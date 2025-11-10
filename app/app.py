import debugpy
debugpy.listen(("0.0.0.0", 5678))
print("🔍 Waiting for debugger attach...")
import uvicorn
import logging
import datetime
from typing import Literal, Tuple, List
from fastapi import FastAPI, HTTPException, BackgroundTasks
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
    """
    Add a new YouTube channel.
    
    Args:
        channel_url: YouTube channel URL
        
    Returns:
        JSONResponse with channel information or error message
    """
    try:
        logger.info(f"Received request to add channel: {channel_url}")
        response = add_channel(channel_url)
        
        if isinstance(response, tuple):
            if len(response) > 0:
                # Channel added successfully
                logger.info(f"Channel added successfully: {response[1]} (ID: {response[0]})")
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
                # Channel already exists
                logger.info(f"Channel already exists: {channel_url}")
                return JSONResponse(
                    content={
                        "status": "success",
                        "message": "Channel already present",
                    },
                    status_code=200,
                )
        else:
            # Invalid URL or unable to fetch channel info
            logger.warning(f"Invalid or inaccessible channel URL: {channel_url}")
            raise HTTPException(
                status_code=400,
                detail="Invalid channel URL or unable to fetch channel information"
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error adding channel {channel_url}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to add channel: {str(e)}"
        )


@app.get("/load_channels")
async def listChannels():
    """
    Get all channels.
    
    Returns:
        JSONResponse with list of all channels or error message
    """
    try:
        channels = get_all_channels()
        
        if channels is None:
            logger.warning("No channels found in database")
            return JSONResponse(
                content={
                    "status": "success",
                    "Channels": [],
                    "message": "No channels found"
                },
                status_code=200,
            )
        
        logger.info(f"Successfully retrieved {len(channels)} channels")
        return JSONResponse(
            content={
                "status": "success",
                "Channels": channels,
            },
            status_code=200,
        )
    except Exception as e:
        logger.error(f"Error loading channels: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to load channels: {str(e)}"
        )


@app.get("/channels/{channel_id}/update_channel")
async def update_channel(channel_id: int, background_tasks: BackgroundTasks):
    """
    Start a background job to update a channel.
    
    This endpoint returns immediately with a job ID. The actual processing
    happens in the background. Use the job status endpoint to check progress.
    
    Args:
        channel_id: Channel ID to update
        background_tasks: FastAPI background tasks
        
    Returns:
        JSONResponse with job ID and status
    """
    from app.modules.jobs.job_manager import job_manager
    from app.modules.update_channel.pipeline import pipeline
    
    try:
        # Create a background job (job_id will be passed to pipeline)
        def run_pipeline_with_job(job_id: str, channel_id: int):
            """Wrapper to pass job_id to pipeline."""
            return pipeline(channel_id, job_id=job_id)
        
        job_id = job_manager.create_job(run_pipeline_with_job, channel_id)
        
        # Start the job in the background
        background_tasks.add_task(job_manager.run_job, job_id)
        
        logger.info(f"Started background job {job_id} for channel {channel_id}")
        
        return JSONResponse(
            content={
                "status": "accepted",
                "message": "Channel update job started",
                "job_id": job_id,
                "channel_id": channel_id,
                "status_endpoint": f"/jobs/{job_id}/status"
            },
            status_code=202,  # Accepted - processing started
        )
    except Exception as e:
        logger.error(f"Error starting update job for channel {channel_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to start channel update: {str(e)}"
        )


@app.get("/jobs/{job_id}/status")
async def get_job_status(job_id: str):
    """
    Get the status of a background job.
    
    Args:
        job_id: Job ID
        
    Returns:
        JSONResponse with job status and progress
    """
    from app.modules.jobs.job_manager import job_manager
    
    try:
        job_status = job_manager.get_job_status(job_id)
        
        if not job_status:
            raise HTTPException(
                status_code=404,
                detail=f"Job {job_id} not found"
            )
        
        return JSONResponse(
            content=job_status,
            status_code=200,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting job status {job_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get job status: {str(e)}"
        )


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
    """
    Get all chats for a channel.
    
    Args:
        channel_id: Channel ID
        
    Returns:
        JSONResponse with list of chats or error message
    """
    try:
        chats = get_all_chats(channel_id)
        
        if chats is None:
            logger.warning(f"No chats found for channel {channel_id}")
            return JSONResponse(
                content={
                    "status": "success",
                    "Chats": [],
                    "message": f"No chats found for channel {channel_id}"
                },
                status_code=200,
            )
        
        logger.info(f"Successfully retrieved {len(chats)} chats for channel {channel_id}")
        return JSONResponse(
            content={
                "status": "success",
                "Chats": chats,
            },
            status_code=200,
        )
    except Exception as e:
        logger.error(f"Error loading chats for channel {channel_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to load chats for channel {channel_id}: {str(e)}"
        )


@app.post("/channels/{channel_id}/add_chat")
async def addChat(channel_id: int):
    """
    Create a new chat for a channel.
    
    Args:
        channel_id: Channel ID
        
    Returns:
        JSONResponse with chat ID or error message
    """
    try:
        chat_id = add_chat(channel_id)
        if chat_id:
            logger.info(f"Successfully created chat {chat_id} for channel {channel_id}")
            return JSONResponse(
                content={
                    "status": "success",
                    "message": "New Chat Created Successfully",
                    "channel_id": channel_id,
                    "chat_id": chat_id,
                },
                status_code=200,
            )
        else:
            logger.warning(f"Failed to create chat for channel {channel_id}")
            raise HTTPException(
                status_code=400,
                detail=f"Unable to add new chat for channel {channel_id}"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating chat for channel {channel_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create chat: {str(e)}"
        )


@app.get("/channel/{channel_id}/chat/{chat_id}")
async def getConversation(channel_id: int, chat_id: int):
    """
    Get conversation messages for a chat.
    
    Args:
        channel_id: Channel ID
        chat_id: Chat ID
        
    Returns:
        JSONResponse with conversation messages or error message
    """
    try:
        global conversation
        conversation = get_conversation(channel_id, chat_id)
        logger.info(f"Successfully retrieved {len(conversation)} messages for chat {chat_id} in channel {channel_id}")
        return JSONResponse(
            content={
                "status": "success",
                "conversation": conversation,
            },
            status_code=200,
        )
    except Exception as e:
        logger.error(f"Error loading conversation for channel {channel_id}, chat {chat_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to load conversation: {str(e)}"
        )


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
