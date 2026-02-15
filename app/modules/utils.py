import re
from typing import Optional, List, Literal
from langchain_experimental.text_splitter import SemanticChunker
from langchain_core.documents import Document
from langchain_chroma import Chroma
from app.modules.models.embedding_model import EmbeddingLoader
from langchain.text_splitter import (
    RecursiveCharacterTextSplitter,
    CharacterTextSplitter,
)
from app.config import VECTOR_DB_DIR, VECTOR_DB_COLLECTION
from dotenv import load_dotenv

load_dotenv()


def sanitize_filename(title: str) -> str:
    sanitized_title = re.sub(r"[^a-zA-Z0-9_]", "", title)
    sanitized_title = sanitized_title.replace(" ", "")
    sanitized_title = sanitized_title.strip()[:255]
    return sanitized_title


def get_splitter(
    text_splitter: Literal["character", "recursive", "semantic"],
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    embedding_model=None,
):
    match text_splitter:
        case "character":
            splitter = CharacterTextSplitter(
                chunk_size=chunk_size, chunk_overlap=chunk_overlap
            )
        case "recursive":
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=chunk_size, chunk_overlap=chunk_overlap
            )
        case "semantic":
            splitter = SemanticChunker(embeddings=embedding_model)
    return splitter


def get_vector_store(collection_name: Optional[str] = None) -> Chroma:
    embedding = EmbeddingLoader(model_type="huggingface")
    target_collection = collection_name or VECTOR_DB_COLLECTION
    vector_store = Chroma(
        collection_name=target_collection,
        embedding_function=embedding.get_embeddings(),
        persist_directory=VECTOR_DB_DIR,
    )
    return vector_store


def pretty_print_docs(docs):
    print(
        f"\n{'-' * 100}\n".join(
            [f"Document {i+1}:\n\n" + d.page_content for i, d in enumerate(docs)]
        )
    )


def stringify_searched_docs(docs: List[Document]) -> str:
    docs_str = ""
    for i, doc in enumerate(docs):
        docs_str += f"""\nKnowledge {i}: \nTitle -> {doc.metadata.get("title")}, 
                        \nUpload Date -> {doc.metadata.get("upload_date")} \n\n{doc.page_content}\n"""
    return docs_str
