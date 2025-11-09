from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import OpenAIEmbeddings
from app.modules.configs.APIKeyManager import GenericAPISettings
from typing import Literal
from dotenv import load_dotenv
import os

load_dotenv()


class EmbeddingLoader:
    def __init__(
        self,
        model_type: Literal["huggingface", "openai"] = "huggingface",
        model_name: str = "BAAI/bge-small-en-v1.5",
        device: str = "cpu",
    ):
        self._embeddings = None
        self._model_name = model_name
        self._device = device
        self.model_type = model_type

    def load_embeddings(self):
        match self.model_type:
            case "huggingface":
                self._embeddings = HuggingFaceEmbeddings(
                    model_name=self._model_name,
                    model_kwargs={"device": self._device},
                    encode_kwargs={"normalize_embeddings": False},
                )
            case "openai":
                settings = GenericAPISettings()
                self._embeddings = OpenAIEmbeddings(
                    model=self._model_name,
                    api_key=settings.get_api_key("openai").get_secret_value(),
                )

    def get_embeddings(self):
        if self._embeddings is None:
            self.load_embeddings()
        return self._embeddings
