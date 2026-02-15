import json
import datetime
from typing import Dict, List, Union
from dotenv import load_dotenv
from langchain_core.documents import Document
from app.modules.utils import get_splitter, get_vector_store
from app.modules.configs.logging_config import get_logger

load_dotenv()

logger = get_logger(__name__)


def load_file(file: str) -> Dict[str, Union[str, List[Dict[str, Union[float, str]]]]]:
    content = None
    with open(file, "r") as f:
        content = json.load(f)
    return content


def ingest_file(file: str, channel_id: int, channel_url: str, video_url: str) -> bool:
    logger.info(f"Ingestion of video '{file.split(".")[0]}'")
    try:
        segments = load_file(file)
        docs: List[Document] = []
        for segment in segments["content"]:
            doc = Document(
                page_content=segment["text"],
                metadata={
                    "channel_id": channel_id,
                    "channel_url": channel_url,
                    "start": segment["start"],
                    "end": segment["end"],
                    "title": segments["title"],
                    "upload_date": segments["upload_date"],
                    "video_id": video_url.split("=")[-1],
                },
            )
            docs.append(doc)

        # Always add documents to global collection
        global_db = get_vector_store()
        global_db.add_documents(docs)
        logger.info(
            "Added video '%s' to global collection (channel_id=%s)",
            segments["title"],
            channel_id,
        )
        
    except Exception as e:
        logger.error(f"Error in ingesting video '{segments.get("title", "unknown")}': {e.__str__()}", exc_info=True)
        return False

    return True
