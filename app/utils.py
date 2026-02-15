import re
from app.modules.models.llm_model import LLMModelManager
from langchain_core.prompts import ChatPromptTemplate
import logging
from json import JSONDecodeError
from typing import List, Dict, Any, Optional, Tuple

from fastapi import HTTPException, Request
from app.modules.chat.utils import (
    add_message_text,
    save_message_channel_links,
    update_chat_label_display,
)


logger = logging.getLogger(__name__)

def sanitize_filename(title: str) -> str:
    sanitized_title = re.sub(r"[^a-zA-Z0-9_]", "", title)
    sanitized_title = sanitized_title.replace(" ", "")
    sanitized_title = sanitized_title.strip()[:255]
    return sanitized_title


def get_llm_response(query: str) -> str:
    llm_model_manager = LLMModelManager()
    llm = llm_model_manager.get_model()
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a helpful assistant that takes a query and give the two words keywords for a Chat Text Label.",
            ),
            ("human", "{query}"),
        ]
    )

    chain = prompt | llm
    response = chain.invoke({"query": query})
    return response.content


async def parse_stream_request(request: Request) -> Tuple[str, List[int]]:
    """
    Parse and validate the stream request body.
    """
    try:
        body = await request.json()
    except JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON body") from exc
    
    query = (body.get("query") or "").strip()
    channel_ids_raw = body.get("channel_ids", [])
    
    if not query:
        raise HTTPException(status_code=400, detail="Query is required")
    
    if not isinstance(channel_ids_raw, list) or not channel_ids_raw:
        raise HTTPException(status_code=400, detail="channel_ids must be a non-empty list")
    
    try:
        channel_ids = [int(cid) for cid in channel_ids_raw]
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="channel_ids must contain integers") from exc
    
    unique_channel_ids: List[int] = []
    seen_channels = set()
    for cid in channel_ids:
        if cid not in seen_channels:
            unique_channel_ids.append(cid)
            seen_channels.add(cid)
    
    if not unique_channel_ids:
        raise HTTPException(status_code=400, detail="channel_ids must contain at least one unique id")
    
    return query, unique_channel_ids


def init_answer_container(channel_ids: List[int]) -> Dict[int, Dict[str, Any]]:
    """
    Initialize the per-channel answer container.
    """
    return {cid: {"text": "", "metadata": []} for cid in channel_ids}


def record_user_prompt(
    chat_id: int,
    query: str,
    channel_ids: List[int],
) -> Optional[int]:
    """
    Persist the user message and channel selection for this turn.
    """
    parent_message_id = add_message_text(
        channel_id=None,
        chat_id=chat_id,
        msg=query,
        msgtype=1,
    )
    
    if parent_message_id:
        try:
            save_message_channel_links(parent_message_id, channel_ids)
        except Exception as link_error:
            logger.error("Failed to save message-channel links: %s", link_error, exc_info=True)
    
    return parent_message_id


def persist_stream_results(
    chat_id: int,
    query: str,
    channel_ids: List[int],
    was_new_chat: bool,
    answer_container: Dict[int, Dict[str, Any]],
    parent_message_id: Optional[int],
) -> None:
    """
    Background task to persist channel responses + metadata.
    """
    try:
        logger.info("Persisting responses for chat %s", chat_id)
        
        for cid in channel_ids:
            payload = answer_container.get(cid, {})
            if not payload.get("text"):
                continue
            
            add_message_text(
                channel_id=cid,
                chat_id=chat_id,
                msg=payload["text"],
                msgtype=2,
                docs=payload.get("metadata"),
                parent_message_id=parent_message_id,
            )
        
        if was_new_chat:
            try:
                label = get_llm_response(query)
                update_chat_label_display(None, chat_id, label)
                logger.info("Generated and updated chat label for new chat %s", chat_id)
            except Exception as label_error:
                logger.error("Error generating label: %s", label_error, exc_info=True)
        
        logger.info("Successfully saved conversation entries for chat %s", chat_id)
    except Exception as db_error:
        logger.error("Error saving to database in background: %s", db_error, exc_info=True)

