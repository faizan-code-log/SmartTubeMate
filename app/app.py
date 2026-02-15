import debugpy
debugpy.listen(("0.0.0.0", 5678))
print("🔍 Waiting for debugger attach...")
import uvicorn
import datetime
import json
from json import JSONDecodeError
import asyncio
from typing import Literal, List, Dict, Any, Optional
from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from fastapi.responses import JSONResponse, StreamingResponse

# Initialize centralized logging (must be imported before other modules)
from app.modules.configs.logging_config import get_logger
from app.modules.chat.chatbot import Chatbot
from app.modules.chat.utils import (
    add_chat,
    is_new_chat,
)
from app.modules.update_channel.yt_channel import (
    add_channel,
    get_all_channels,
    get_all_chats,
    get_conversation,
)
from app.modules.utils import stringify_searched_docs, pretty_print_docs
from app.utils import (
    parse_stream_request,
    init_answer_container,
    record_user_prompt,
    persist_stream_results,
)
from fastapi.middleware.cors import CORSMiddleware


# Get logger for this module
logger = get_logger(__name__)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Or specify the origin where your frontend is hosted
    allow_credentials=True,
    allow_methods=["*"],  # Allow all methods like POST, GET, etc.
    allow_headers=["*"],  # Allow all headers
)

YOUTUBE_CHANNEL_LINK = "https://www.youtube.com/c/BBCNews/videos"
chatbot = Chatbot()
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
    """
    Load/switch to a channel for chatting.
    
    Args:
        channel_id: Channel ID to load
        
    Returns:
        JSONResponse with status
    """
    try:
        global chatbot
        
        # Initialize chatbot if not already initialized (one-time)
        if chatbot is None:
            logger.info("Initializing chatbot (first time)...")
            chatbot = Chatbot()
        
        # Load channel-specific resources
        chatbot.load_channel(channel_id)
        
        logger.info(f"Successfully loaded channel {channel_id}")
        return JSONResponse(
            content={
                "status": "success",
                "channel_id": channel_id,
                "message": "Channel loaded successfully"
            },
            status_code=200
        )
    except Exception as e:
        logger.error(f"Error loading channel {channel_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to load channel {channel_id}: {str(e)}"
        )


def _build_chats_response(limit: Optional[int] = None) -> JSONResponse:
    try:
        chats = get_all_chats(limit=limit)
        logger.info("Retrieved %s chats (limit=%s)", len(chats) if chats else 0, limit)
        return JSONResponse(
            content={
                "status": "success",
                "Chats": chats or [],
            },
            status_code=200,
        )
    except Exception as e:
        logger.error(f"Error loading chats: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to load chats: {str(e)}"
        )


@app.get("/chats")
async def listChats(limit: int = 50):
    """
    Get recent chats (channel-agnostic).
    """
    return _build_chats_response(limit=limit)


@app.get("/channels/{channel_id}/chats")
async def listChatsLegacy(channel_id: int, limit: int = 50):
    """
    Legacy endpoint preserved for backward compatibility.
    Channel ID is ignored because chats are now channel-agnostic.
    """
    logger.warning("Deprecated endpoint /channels/%s/chats called; returning global chat list", channel_id)
    return _build_chats_response(limit=limit)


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


@app.get("/chat/{chat_id}")
async def getConversation(chat_id: int):
    """
    Get conversation messages for a chat.
    
    Args:
        chat_id: Chat ID
        
    Returns:
        JSONResponse with conversation messages or error message
    """
    try:
        global conversation
        conversation = get_conversation(chat_id)
        logger.info(f"Successfully retrieved {len(conversation)} messages for chat {chat_id}")
        return JSONResponse(
            content={
                "status": "success",
                "conversation": conversation,
            },
            status_code=200,
        )
    except Exception as e:
        logger.error(f"Error loading conversation for chat {chat_id}: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to load conversation: {str(e)}"
        )

@app.post("/chat/{chat_id}/stream")
async def stream_chat_response(
    chat_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
):
    """
    Stream chat response using Server-Sent Events (SSE).
    
    Args:
        chat_id: Chat ID
        request: FastAPI request object (contains query + channel_ids in body)
        background_tasks: FastAPI background tasks for async DB operations
        
    Returns:
        StreamingResponse with text/event-stream content type
    """
    try:
        query, unique_channel_ids = await parse_stream_request(request)
        
        global chatbot
        if chatbot is None:
            chatbot = Chatbot()
        
        answer_container = init_answer_container(unique_channel_ids)
        was_new_chat = is_new_chat(None, chat_id)
        parent_message_id = record_user_prompt(chat_id, query, unique_channel_ids)
        
        async def stream_channel(
            target_channel_id: int,
            docs: List[Any],
            queue: asyncio.Queue,
        ):
            metadata = [doc.metadata for doc in docs]
            await queue.put(
                {
                    "type": "metadata",
                    "channelId": target_channel_id,
                    "metadata": metadata,
                }
            )
            
            docs_str = stringify_searched_docs(docs)
            answer = ""
            
            try:
                async for chunk in chatbot.chain.astream(
                    {
                        "date": datetime.datetime.today().strftime('%Y-%m-%d'),
                        "context": docs_str,
                        "query": query,
                    }
                ):
                    for token in chunk:
                        answer += token
                        await queue.put(
                            {
                                "type": "token",
                                "channelId": target_channel_id,
                                "token": token,
                            }
                        )
                
                answer_container[target_channel_id]["text"] = answer
                answer_container[target_channel_id]["metadata"] = metadata
                
                await queue.put(
                    {
                        "type": "complete",
                        "channelId": target_channel_id,
                        "answer": answer,
                        "metadata": metadata,
                    }
                )
            except Exception as worker_error:
                logger.error(
                    "Error streaming response for channel %s: %s",
                    target_channel_id,
                    worker_error,
                    exc_info=True,
                )
                await queue.put(
                    {
                        "type": "error",
                        "channelId": target_channel_id,
                        "error": str(worker_error),
                    }
                )
        
        async def generate_response():
            docs_by_channel = chatbot.get_ordered_docs(query, channel_ids=unique_channel_ids)
            
            queue: asyncio.Queue = asyncio.Queue()
            pending = set(unique_channel_ids)
            tasks = [
                asyncio.create_task(
                    stream_channel(channel, docs_by_channel.get(channel, []), queue)
                )
                for channel in unique_channel_ids
            ]
            
            try:
                while pending:
                    event = await queue.get()
                    event_type = event.pop("type", "data")
                    
                    if event_type in ("metadata", "complete", "error"):
                        yield f"event: {event_type}\n"
                    yield f"data: {json.dumps(event)}\n\n"
                    
                    if event_type in ("complete", "error"):
                        pending.discard(event.get("channelId"))
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
        
        background_tasks.add_task(
            persist_stream_results,
            chat_id,
            query,
            unique_channel_ids,
            was_new_chat,
            answer_container,
            parent_message_id,
        )
        
        return StreamingResponse(
            generate_response(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in stream_chat_response: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to stream response: {str(e)}"
        )

