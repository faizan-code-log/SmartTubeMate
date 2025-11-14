from operator import itemgetter
from typing import Literal, List, Optional, Union, Any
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
from app.modules.chat.utils import get_channel_collection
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
            similarity_threshold=0.76
        )
        self.pipeline_compressor = DocumentCompressorPipeline(
            transformers=[self.splitter, self.redundant_filter, self.relevant_filter]
        )
        
        self.channel_id: Optional[int] = None
        self.collection_name: Optional[str] = None
        self.retriever: Optional[Union[Any, ContextualCompressionRetriever]] = None
        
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
            self.channel_id = channel_id
            self.collection_name = get_channel_collection(channel_id)
            
            if not self.collection_name:
                raise ValueError(f"Collection name not found for channel {channel_id}")
            
            self.retriever = self._create_retriever(
                collection_name=self.collection_name,
                retriever_type=retriever_type
            )
            
            logger.info(f"Channel {channel_id} loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load channel {channel_id}: {str(e)}", exc_info=True)
            self.channel_id = None
            self.collection_name = None
            self.retriever = None
            raise RuntimeError(f"Failed to load channel {channel_id}: {str(e)}") from e

    def _create_retriever(
        self,
        collection_name: str,
        k: int = 10,
        retriever_type: Literal["vector", "compressed"] = "compressed",
    ) -> Union[Any, ContextualCompressionRetriever]:
        """
        Create retriever for a channel.
        
        Args:
            collection_name: Vector store collection name
            k: Number of documents to retrieve
            retriever_type: Type of retriever ("vector" or "compressed")
            
        Returns:
            Retriever instance
            
        Raises:
            ValueError: If collection_name is empty or retriever_type is invalid
            RuntimeError: If vector store or retriever creation fails
        """
        if not collection_name or not isinstance(collection_name, str):
            raise ValueError(f"Invalid collection_name: {collection_name}")
        
        if retriever_type not in ("vector", "compressed"):
            raise ValueError(f"Invalid retriever_type: {retriever_type}. Must be 'vector' or 'compressed'")
        
        try:
            vector_store = get_vector_store(collection_name)
            vector_retriever = vector_store.as_retriever(
                search_type="mmr",
                search_kwargs={"k": k}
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
            logger.error(f"Failed to create retriever for collection {collection_name}: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to create retriever: {str(e)}") from e

    def get_ordered_docs(self, input_query: str) -> List[Document]:
        """
        Retrieve documents for a query using the current channel's retriever.
        
        Args:
            input_query: User query string
            
        Returns:
            List of relevant documents
            
        Raises:
            ValueError: If no channel is loaded or input_query is empty
            RuntimeError: If document retrieval fails
        """
        if self.retriever is None:
            raise ValueError("No channel loaded. Call load_channel() first.")
        
        if not input_query or not isinstance(input_query, str) or not input_query.strip():
            raise ValueError("input_query must be a non-empty string")
        
        try:
            logger.debug(f"Retrieving docs for query: {input_query[:50]}...")
            docs = self.retriever.invoke(input=input_query)
            logger.debug(f"Retrieved {len(docs)} documents")
            return docs
        except Exception as e:
            logger.error(f"Failed to retrieve documents for query: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to retrieve documents: {str(e)}") from e