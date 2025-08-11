import logging
import json
import datetime
from typing import Dict, List, Union
from dotenv import load_dotenv
from langchain_core.documents import Document
from modules.utils import get_splitter, get_vector_store
from config import CHANNEL_NAME
from modules.configs.database import (
    get_db_session,
    get_publish_date,
    get_title_by_url,
)

load_dotenv()

logging.basicConfig(
    filename="./app/logs/ingestion_pipeline.log",
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


def load_file(file: str) -> Dict[str, Union[str, List[Dict[str, Union[float, str]]]]]:
    content = None
    with open(file, "r") as f:
        content = json.load(f)
    return content


def ingest_file(file: str, channel_url: str, video_url: str) -> bool:
    # logging.info(f"Ingestion of video '{file.split(".")[0]}'")
    try:
        segments = load_file(file)
        docs: List[Document] = []
        for segment in segments["content"]:
            doc = Document(
                page_content=segment["text"],
                metadata={
                    "start": segment["start"],
                    "end": segment["end"],
                    "title": segments["title"],
                    "upload_date": segments["upload_date"],
                    "video_id": video_url.split("=")[-1],
                },
            )
            docs.append(doc)

        # Get Chroma Vector Db
        collection = channel_url.split("/")[-1]
        db = get_vector_store(collection_name=collection)
        db.add_documents(docs)

        # logging.info(f"Added video '{segments["title"]}' in vector database")
    except Exception as e:
        # logging.error(f"Error in ingesting video '{segments["title"]}': {e.__str__()}")
        return False

    return True
