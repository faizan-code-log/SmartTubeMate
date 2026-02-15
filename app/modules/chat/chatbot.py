from operator import itemgetter
from typing import Literal, List, Optional, Union, Any, Dict
from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain.prompts import ChatPromptTemplate
from langchain.retrievers import ContextualCompressionRetriever
from langchain.retrievers.document_compressors import EmbeddingsFilter
from langchain.schema.output_parser import StrOutputParser
from langchain.retrievers.document_compressors import DocumentCompressorPipeline
from langchain_community.document_transformers import EmbeddingsRedundantFilter

from app.modules.models.llm_model import LLMModelManager
from app.modules.models.embedding_model import EmbeddingLoader
from app.modules.chat.prompt import chat_prompt
from app.modules.utils import get_splitter, get_vector_store
from app.modules.configs.logging_config import get_logger

load_dotenv(override=True)

logger = get_logger(__name__)


class Chatbot:
    """
    Chatbot with separated initialization for fast channel switching.
    
    Constructor initializes shared resources (LLM, embeddings, splitter, prompt, chain, filters)
    once. load_channel() loads channel-specific resources (collection, retriever) per channel.
    """
    
    def __init__(self):
        logger.info("Initializing shared chatbot resources...")
        
        llm_loader = LLMModelManager()
        embedding_loader = EmbeddingLoader(model_type="huggingface")
        
        self.llm = llm_loader.get_model()
        self.embeddings = embedding_loader.get_embeddings()
        self.splitter = get_splitter("recursive")
        
        self.prompt = ChatPromptTemplate.from_template(chat_prompt)
        self.chain = (
            {
                "context": itemgetter("context"),
                "query": itemgetter("query"),
                "date": itemgetter("date"),
            }
            | self.prompt
            | self.llm
            | StrOutputParser()
        )
        
        self.redundant_filter = EmbeddingsRedundantFilter(embeddings=self.embeddings)
        self.relevant_filter = EmbeddingsFilter(
            embeddings=self.embeddings,
            similarity_threshold=0.60
        )
        self.pipeline_compressor = DocumentCompressorPipeline(
            transformers=[self.splitter, self.redundant_filter, self.relevant_filter]
        )
        
        self.vector_store = get_vector_store()
        self.default_channel_ids: List[int] = []
        
        logger.info("Shared chatbot resources initialized")
    
    def load_channel(self, channel_id: int, retriever_type: Literal["vector", "compressed"] = "vector") -> None:
        """
        Load channel-specific resources for a given channel.
        
        Args:
            channel_id: Channel ID to load
            retriever_type: Type of retriever ("vector" or "compressed")
            
        Raises:
            ValueError: If channel_id is invalid
            RuntimeError: If channel collection or retriever creation fails
        """
        if not isinstance(channel_id, int) or channel_id <= 0:
            raise ValueError(f"Invalid channel_id: {channel_id}. Must be a positive integer.")
        
        logger.info(f"Loading channel-specific resources for channel {channel_id}...")
        
        try:
            self._validate_channel_id(channel_id)
            self.default_channel_ids = [channel_id]
            logger.info(f"Default channel set to {channel_id}")
        except Exception as e:
            logger.error(f"Failed to load channel {channel_id}: {str(e)}", exc_info=True)
            self.default_channel_ids = []
            raise RuntimeError(f"Failed to load channel {channel_id}: {str(e)}") from e

    @staticmethod
    def _validate_channel_id(channel_id: int) -> None:
        if not isinstance(channel_id, int) or channel_id <= 0:
            raise ValueError(f"Invalid channel_id: {channel_id}. Must be a positive integer.")

    def _create_retriever(
        self,
        channel_ids: List[int],
        k: int = 10,
        retriever_type: Literal["vector", "compressed"] = "compressed",
    ) -> Union[Any, ContextualCompressionRetriever]:
        """
        Create retriever for a channel.
        
        Args:
            channel_ids: Channel IDs used for scoping search/filter
            k: Number of documents to retrieve
            retriever_type: Type of retriever ("vector" or "compressed")
            
        Returns:
            Retriever instance
            
        Raises:
            ValueError: If retriever_type is invalid
            RuntimeError: If vector store or retriever creation fails
        """
        if not channel_ids:
            raise ValueError("channel_ids must contain at least one ID")
        for cid in channel_ids:
            self._validate_channel_id(cid)

        if retriever_type not in ("vector", "compressed"):
            raise ValueError(f"Invalid retriever_type: {retriever_type}. Must be 'vector' or 'compressed'")
        
        try:
            filter_clause = self._build_filter(channel_ids)
            search_kwargs = {
                "k": k,
                "filter": filter_clause,
            }
            vector_store = self.vector_store
            vector_retriever = vector_store.as_retriever(
                search_type="mmr",
                search_kwargs=search_kwargs
            )
            
            compression_retriever = ContextualCompressionRetriever(
                base_compressor=self.pipeline_compressor,
                base_retriever=vector_retriever,
            )
            
            match retriever_type:
                case "vector":
                    return vector_retriever
                case "compressed":
                    return compression_retriever
        except Exception as e:
            logger.error(f"Failed to create retriever for channels {channel_ids}: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to create retriever: {str(e)}") from e

    def _build_filter(self, channel_ids: List[int]) -> Dict[str, Any]:
        """
        Build a Chroma metadata filter that matches any of the requested channel IDs.
        Handles both integer and string representations since legacy data may
        have stored channel identifiers as strings.
        """
        if not channel_ids:
            raise ValueError("channel_ids must contain at least one ID")
        
        clauses = []
        for cid in channel_ids:
            clauses.append({"channel_id": cid})
            clauses.append({"channel_id": str(cid)})
        
        if len(clauses) == 1:
            return clauses[0]
        
        return {"$or": clauses}

    def get_ordered_docs(
        self,
        input_query: str,
        channel_ids: Optional[List[int]] = None,
        k_per_channel: int = 5,
        retriever_type: Literal["vector", "compressed"] = "compressed",
    ) -> Dict[int, List[Document]]:
        """
        Retrieve documents for a query, grouped by channel.
        
        Args:
            channel_ids: List of channel IDs to include (defaults to previously loaded channel)
            k_per_channel: Max number of docs to keep per channel
            retriever_type: Retriever variant to use
            input_query: User query string
            
        Returns:
            Dict[channel_id, List[Document]]
        """
        if not input_query or not isinstance(input_query, str) or not input_query.strip():
            raise ValueError("input_query must be a non-empty string")
        
        target_channels = channel_ids or self.default_channel_ids
        if not target_channels:
            raise ValueError("channel_ids must be provided or load_channel() must be called first.")

        unique_channels: List[int] = []
        seen = set()
        for cid in target_channels:
            if cid not in seen:
                self._validate_channel_id(cid)
                unique_channels.append(cid)
                seen.add(cid)
        
        try:
            total_k = max(k_per_channel * len(unique_channels), len(unique_channels))
            retriever = self._create_retriever(
                channel_ids=unique_channels,
                k=total_k,
                retriever_type=retriever_type,
            )
            logger.debug(
                "Retrieving docs for query: %s... (channels=%s, total_k=%s)",
                input_query[:50],
                unique_channels,
                total_k,
            )
            docs = retriever.invoke(input=input_query)
            grouped: Dict[int, List[Document]] = {cid: [] for cid in unique_channels}
            for doc in docs:
                doc_channel = doc.metadata.get("channel_id")
                if doc_channel not in grouped:
                    continue
                channel_docs = grouped[doc_channel]
                if len(channel_docs) >= k_per_channel:
                    continue
                channel_docs.append(doc)
            return grouped
        except Exception as e:
            logger.error(f"Failed to retrieve documents for query: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to retrieve documents: {str(e)}") from e

    def is_channel_loaded(self, channel_id: int) -> bool:
        """Check if the default loaded channel matches."""
        return self.default_channel_ids == [channel_id]