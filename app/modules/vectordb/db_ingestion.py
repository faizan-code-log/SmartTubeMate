import os
import logging
from typing import Optional, List, Literal
from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_experimental.text_splitter import SemanticChunker
from langchain.text_splitter import (
    RecursiveCharacterTextSplitter,
    CharacterTextSplitter,
)
from langchain_chroma import Chroma
from modules.vectordb.embedding_model import EmbeddingLoader
from modules.configs.database import (
    get_db_session,
    get_publish_date,
)

load_dotenv()

logging.basicConfig(
    filename="./app/logs/ingestion_pipeline.log",
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


def get_vector_store() -> Chroma:
    embedding = EmbeddingLoader(model_type="huggingface")
    vector_store = Chroma(
        collection_name="BBCNews",
        embedding_function=embedding.get_embeddings(),
        persist_directory="./app/database",
    )
    return vector_store


def load_file(file: str) -> str:
    content = ""
    with open(file, "r") as f:
        content += f.read()
    return content


def splitting_text(
    documents: List[Document],
    text_splitter: Literal["character", "recursive", "semantic"],
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    embedding_model=None,
) -> List[Document]:

    match text_splitter:
        case "character":
            text_splitter = CharacterTextSplitter(
                chunk_size=chunk_size, chunk_overlap=chunk_overlap
            )
            docs = text_splitter.split_documents(documents)
        case "recursive":
            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=chunk_size, chunk_overlap=chunk_overlap
            )
            docs = text_splitter.split_documents(documents)
        case "semantic":
            text_splitter = SemanticChunker(embeddings=embedding_model)
            docs = text_splitter.split_documents(documents)
    return docs


def ingest_file(file: str) -> bool:
    logging.info(f"Adding video '{file.split(" ")[0]}' ingestion pipeline ...")
    try:
        video_title = file.split("\\")[-1].split(".")[0]
        print("Video Title in Ingestion Function: ", video_title)
        content = load_file(file)
        for session in get_db_session():
            upload_date = get_publish_date(session=session, title=video_title)

        docs = splitting_text(
            documents=[
                Document(
                    page_content=content,
                    metadata={"Title": video_title, "Upload_Date": upload_date.strftime('%Y-%m-%d')},
                )
            ],
            text_splitter="recursive",
        )
        db = get_vector_store()
        db.add_documents(docs)

        logging.info(f"Added video '{video_title}' in vector database")
    except Exception as e:
        logging.error(f"Error in ingesting video '{video_title}': {e.__str__()}")
        return False

    return True
