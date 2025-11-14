"""
Embedding Model Service

A production-ready, plug-and-play embedding model manager with:
- Singleton pattern for model reuse
- Multiple provider support (HuggingFace, OpenAI, etc.)
- Environment-based configuration
- Thread-safe initialization
- Lazy loading
- Comprehensive error handling
"""

import os
from app.modules.configs.logging_config import get_logger
import threading
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, Literal, Protocol
from enum import Enum

from dotenv import load_dotenv
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import OpenAIEmbeddings
from langchain_core.embeddings import Embeddings as LangchainEmbeddings

from app.modules.configs.APIKeyManager import GenericAPISettings

load_dotenv()

# Configure logging
logger = get_logger(__name__)


class EmbeddingProvider(str, Enum):
    """Supported embedding providers."""
    HUGGINGFACE = "huggingface"
    OPENAI = "openai"
    # Add more providers as needed


class EmbeddingConfig:
    """Configuration for embedding models."""
    
    def __init__(
        self,
        provider: EmbeddingProvider = EmbeddingProvider.HUGGINGFACE,
        model_name: Optional[str] = None,
        device: str = "cpu",
        normalize_embeddings: bool = False,
        **kwargs
    ):
        self.provider = provider
        self.model_name = model_name or self._get_default_model_name(provider)
        self.device = device
        self.normalize_embeddings = normalize_embeddings
        self.extra_kwargs = kwargs
    
    @staticmethod
    def _get_default_model_name(provider: EmbeddingProvider) -> str:
        """Get default model name for provider."""
        defaults = {
            EmbeddingProvider.HUGGINGFACE: "BAAI/bge-small-en-v1.5",
            EmbeddingProvider.OPENAI: "text-embedding-3-small",
        }
        return defaults.get(provider, "BAAI/bge-small-en-v1.5")
    
    @classmethod
    def from_env(cls) -> "EmbeddingConfig":
        """Create configuration from environment variables."""
        provider_str = os.getenv("EMBEDDING_PROVIDER", "huggingface").lower()
        try:
            provider = EmbeddingProvider(provider_str)
        except ValueError:
            logger.warning(f"Unknown provider '{provider_str}', defaulting to huggingface")
            provider = EmbeddingProvider.HUGGINGFACE
        
        return cls(
            provider=provider,
            model_name=os.getenv("EMBEDDING_MODEL_NAME"),
            device=os.getenv("EMBEDDING_DEVICE", "cpu"),
            normalize_embeddings=os.getenv("EMBEDDING_NORMALIZE", "false").lower() == "true",
        )


class EmbeddingProviderInterface(ABC):
    """Interface for embedding providers."""
    
    @abstractmethod
    def create_embeddings(self, config: EmbeddingConfig) -> LangchainEmbeddings:
        """Create and return an embedding model instance."""
        pass


class HuggingFaceProvider(EmbeddingProviderInterface):
    """HuggingFace embedding provider implementation."""
    
    def create_embeddings(self, config: EmbeddingConfig) -> LangchainEmbeddings:
        """Create HuggingFace embeddings."""
        try:
            logger.info(f"Loading HuggingFace model: {config.model_name} on {config.device}")
            return HuggingFaceEmbeddings(
                model_name=config.model_name,
                model_kwargs={"device": config.device},
                encode_kwargs={"normalize_embeddings": config.normalize_embeddings},
            )
        except Exception as e:
            logger.error(f"Failed to load HuggingFace model {config.model_name}: {str(e)}")
            raise RuntimeError(f"Failed to initialize HuggingFace embeddings: {str(e)}") from e


class OpenAIProvider(EmbeddingProviderInterface):
    """OpenAI embedding provider implementation."""
    
    def create_embeddings(self, config: EmbeddingConfig) -> LangchainEmbeddings:
        """Create OpenAI embeddings."""
        try:
            settings = GenericAPISettings()
            api_key = settings.get_api_key("openai").get_secret_value()
            
            logger.info(f"Loading OpenAI model: {config.model_name}")
            return OpenAIEmbeddings(
                model=config.model_name,
                api_key=api_key,
                **config.extra_kwargs
            )
        except ValueError as e:
            logger.error(f"API key not found for OpenAI: {str(e)}")
            raise RuntimeError(f"OpenAI API key not configured: {str(e)}") from e
        except Exception as e:
            logger.error(f"Failed to load OpenAI model {config.model_name}: {str(e)}")
            raise RuntimeError(f"Failed to initialize OpenAI embeddings: {str(e)}") from e


class EmbeddingModelManager:
    """
    Singleton manager for embedding models.
    
    Ensures only one instance of each model configuration is loaded,
    reducing memory usage and improving performance.
    
    Usage:
        # New style (recommended)
        manager = EmbeddingModelManager(config=EmbeddingConfig.from_env())
        
        # Old style (backward compatible)
        manager = EmbeddingModelManager(model_type="huggingface", model_name="BAAI/bge-small-en-v1.5")
        
        # Environment-based (default)
        manager = EmbeddingModelManager()
    """
    
    _instances: Dict[str, "EmbeddingModelManager"] = {}
    _lock = threading.Lock()
    
    def __new__(
        cls,
        config: Optional[EmbeddingConfig] = None,
        model_type: Optional[Literal["huggingface", "openai"]] = None,
        model_name: Optional[str] = None,
        device: Optional[str] = None,
        **kwargs
    ):
        """Create or return existing instance based on configuration."""
        # Handle backward compatibility with old-style parameters
        if config is None and (model_type is not None or model_name is not None or device is not None):
            # Old-style initialization
            provider = EmbeddingProvider(model_type) if model_type else EmbeddingProvider.HUGGINGFACE
            config = EmbeddingConfig(
                provider=provider,
                model_name=model_name,
                device=device or "cpu",
                **kwargs
            )
        elif config is None:
            # Default: load from environment
            config = EmbeddingConfig.from_env()
        
        # Create a unique key for this configuration
        config_key = f"{config.provider.value}:{config.model_name}:{config.device}"
        
        if config_key not in cls._instances:
            with cls._lock:
                # Double-check locking pattern
                if config_key not in cls._instances:
                    instance = super(EmbeddingModelManager, cls).__new__(cls)
                    instance._config = config
                    instance._embeddings: Optional[LangchainEmbeddings] = None
                    instance._initialized = False
                    instance._init_lock = threading.Lock()
                    cls._instances[config_key] = instance
                    logger.info(f"Created new EmbeddingModelManager instance for {config_key}")
        
        return cls._instances[config_key]
    
    def __init__(
        self,
        config: Optional[EmbeddingConfig] = None,
        model_type: Optional[Literal["huggingface", "openai"]] = None,
        model_name: Optional[str] = None,
        device: Optional[str] = None,
        **kwargs
    ):
        """Initialize the manager (only called once per instance)."""
        if not hasattr(self, "_initialized"):
            # Config is already set in __new__, just ensure it exists
            if not hasattr(self, "_config"):
                if config is None and (model_type is not None or model_name is not None or device is not None):
                    provider = EmbeddingProvider(model_type) if model_type else EmbeddingProvider.HUGGINGFACE
                    self._config = EmbeddingConfig(
                        provider=provider,
                        model_name=model_name,
                        device=device or "cpu",
                        **kwargs
                    )
                else:
                    self._config = config or EmbeddingConfig.from_env()
            
            self._embeddings: Optional[LangchainEmbeddings] = None
            self._initialized = False
            self._init_lock = threading.Lock()
    
    def _get_provider(self) -> EmbeddingProviderInterface:
        """Get the appropriate provider implementation."""
        providers = {
            EmbeddingProvider.HUGGINGFACE: HuggingFaceProvider(),
            EmbeddingProvider.OPENAI: OpenAIProvider(),
        }
        
        provider = providers.get(self._config.provider)
        if provider is None:
            raise ValueError(f"Unsupported embedding provider: {self._config.provider}")
        
        return provider
    
    def load_embeddings(self) -> LangchainEmbeddings:
        """Load embeddings (thread-safe, lazy loading)."""
        if self._embeddings is not None:
            return self._embeddings
        
        with self._init_lock:
            # Double-check locking
            if self._embeddings is not None:
                return self._embeddings
            
            logger.info(f"Initializing embeddings: {self._config.provider.value} - {self._config.model_name}")
            provider = self._get_provider()
            self._embeddings = provider.create_embeddings(self._config)
            self._initialized = True
            logger.info("Embeddings initialized successfully")
            
            return self._embeddings
    
    def get_embeddings(self) -> LangchainEmbeddings:
        """Get embeddings instance (lazy loads if needed)."""
        if not self._initialized:
            return self.load_embeddings()
        return self._embeddings
    
    def reload(self) -> LangchainEmbeddings:
        """Force reload of embeddings."""
        with self._init_lock:
            logger.info("Reloading embeddings...")
            self._embeddings = None
            self._initialized = False
            return self.load_embeddings()
    
    @property
    def is_loaded(self) -> bool:
        """Check if embeddings are loaded."""
        return self._embeddings is not None
    
    @property
    def config(self) -> EmbeddingConfig:
        """Get current configuration."""
        return self._config


# Backward compatibility alias
EmbeddingLoader = EmbeddingModelManager


# Convenience function for quick access
def get_embedding_model(
    provider: Optional[Literal["huggingface", "openai"]] = None,
    model_name: Optional[str] = None,
    device: Optional[str] = None
) -> LangchainEmbeddings:
    """
    Convenience function to get embedding model.
    
    Args:
        provider: Embedding provider ("huggingface" or "openai")
        model_name: Model name (optional, uses defaults if not provided)
        device: Device for local models ("cpu" or "cuda")
    
    Returns:
        LangchainEmbeddings instance
    """
    config_kwargs = {}
    if provider:
        config_kwargs["provider"] = EmbeddingProvider(provider)
    if model_name:
        config_kwargs["model_name"] = model_name
    if device:
        config_kwargs["device"] = device
    
    config = EmbeddingConfig(**config_kwargs) if config_kwargs else EmbeddingConfig.from_env()
    manager = EmbeddingModelManager(config)
    return manager.get_embeddings()
