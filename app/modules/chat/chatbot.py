from operator import itemgetter
from typing import Literal, Tuple, List, Dict
from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain.prompts import ChatPromptTemplate
from langchain.retrievers import ContextualCompressionRetriever
from langchain.retrievers.document_compressors import EmbeddingsFilter
from langchain.schema.output_parser import StrOutputParser
from langchain.retrievers.document_compressors import (
    DocumentCompressorPipeline,
    CrossEncoderReranker,
)
from langchain_community.document_transformers import EmbeddingsRedundantFilter
from langchain_community.cross_encoders import HuggingFaceCrossEncoder

from app.modules.models.llm_model import LLMModelManager
from app.modules.models.embedding_model import EmbeddingLoader
from app.modules.chat.prompt import chat_prompt
from app.modules.configs.database import get_channel_url, get_db_session, get_channel_name
from app.modules.utils import get_splitter, get_vector_store, stringify_searched_docs
from app.modules.chat.utils import get_channel, get_channel_collection

load_dotenv(override=True)


class Chatbot:
    def __init__(self, channel_id: int):
        llm_loader = LLMModelManager()
        embedding_loader = EmbeddingLoader(model_type="huggingface")

        self.channel_name = get_channel(channel_id)
        self.llm = llm_loader.get_model()
        self.embeddings = embedding_loader.get_embeddings()
        self.splitter = get_splitter("recursive")
        collection = get_channel_collection(channel_id)
        self.retriever = self.get_retriever(
            collection_name=collection, retriever_type="vector"
        )

        # self.reordering = LongContextReorder()

        self.prompt = ChatPromptTemplate.from_template(chat_prompt)
        self.chain = (  # Langchain Expression Language
            {
                "context": itemgetter("context"),
                "query": itemgetter("query"),
                "date": itemgetter("date"),
            }
            | self.prompt
            | self.llm
            | StrOutputParser()
        )

    def get_retriever(
        self,
        collection_name: str,
        k=10,
        retriever_type: Literal["vector", "compressed"] = "compressed",
    ):
        # cross_encoder_model = HuggingFaceCrossEncoder(
        #     model_name="BAAI/bge-reranker-base"
        # )

        # reranker = CrossEncoderReranker(model=cross_encoder_model, top_n=5)
        redundant_filter = EmbeddingsRedundantFilter(embeddings=self.embeddings)
        relevant_filter = EmbeddingsFilter(
            embeddings=self.embeddings, similarity_threshold=0.76
        )
        pipeline_compressor = DocumentCompressorPipeline(
            transformers=[self.splitter, redundant_filter, relevant_filter]
        )
        vector_store = get_vector_store(collection_name)
        vector_retriever = vector_store.as_retriever(
            search_type="mmr", search_kwargs={"k": k}
        )
        compression_retriever = ContextualCompressionRetriever(
            base_compressor=pipeline_compressor,
            base_retriever=vector_retriever,
        )
        match retriever_type:
            case "vector":
                return vector_retriever
            case "compressed":
                return compression_retriever

    def get_ordered_docs(self, input_query: str):
        print("Getting docs from retriever")
        docs = self.retriever.invoke(input=input_query)
        print("retreived docs from retreiver")
        # docs = self.splitter.transform_documents(docs)
        # docs = self.reordering.transform_documents(docs)
        # docs_str = stringify_searched_docs(docs)
        print("Returned docs")
        # print(docs_str)
        return docs

    # def chat(self, input_query: str) -> Tuple[str, List[Dict]]:
    #     docs = self.get_ordered_docs(input_query)
    #     docs_str = stringify_searched_docs(docs)

    #     answer = self.chain.invoke(
    #         {
    #             "channel": self.channel_name,
    #             "query": input_query,
    #             "context": docs_str,
    #         },
    #     )
    #     async for chunk in self.chain.astream(
    #         {
    #             "channel": self.channel_name,
    #             "query": input_query,
    #             "context": docs_str,
    #         }
    #     ):
    #         print(chunk, end="|", flush=True)
    #     docs_metadata = [doc.metadata for doc in docs]
    #     return (answer, docs_metadata)
