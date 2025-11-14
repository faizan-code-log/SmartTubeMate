"""
LLM Model Service

A production-ready, plug-and-play LLM model manager with:
- Singleton pattern for model reuse
- Multiple provider support (Google Gemini, OpenAI, etc.)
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
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.language_models import BaseChatModel

from app.modules.configs.APIKeyManager import GenericAPISettings

load_dotenv()

# Configure logging
logger = get_logger(__name__)


class LLMProvider(str, Enum):
    """Supported LLM providers."""
    GOOGLE = "google"
    OPENAI = "openai"
    # Add more providers as needed (Anthropic, Cohere, etc.)


class LLMConfig:
    """Configuration for LLM models."""
    
    def __init__(
        self,
        provider: LLMProvider = LLMProvider.GOOGLE,
        model_name: Optional[str] = None,
        temperature: float = 0,
        max_tokens: Optional[int] = None,
        timeout: Optional[int] = None,
        max_retries: int = 2,
        disable_streaming: bool = False,
        **kwargs
    ):
        self.provider = provider
        self.model_name = model_name or self._get_default_model_name(provider)
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.max_retries = max_retries
        self.disable_streaming = disable_streaming
        self.extra_kwargs = kwargs
    
    @staticmethod
    def _get_default_model_name(provider: LLMProvider) -> str:
        """Get default model name for provider."""
        defaults = {
            LLMProvider.GOOGLE: "gemini-2.5-flash",  # Match original default
            LLMProvider.OPENAI: "gpt-4o-mini",
        }
        return defaults.get(provider, "gemini-2.5-flash")
    
    @classmethod
    def from_env(cls) -> "LLMConfig":
        """Create configuration from environment variables."""
        provider_str = os.getenv("LLM_PROVIDER", "google").lower()
        try:
            provider = LLMProvider(provider_str)
        except ValueError:
            logger.warning(f"Unknown provider '{provider_str}', defaulting to google")
            provider = LLMProvider.GOOGLE
        
        return cls(
            provider=provider,
            model_name=os.getenv("LLM_MODEL_NAME"),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0")),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS")) if os.getenv("LLM_MAX_TOKENS") else None,
            timeout=int(os.getenv("LLM_TIMEOUT")) if os.getenv("LLM_TIMEOUT") else None,
            max_retries=int(os.getenv("LLM_MAX_RETRIES", "2")),
            disable_streaming=os.getenv("LLM_DISABLE_STREAMING", "false").lower() == "true",
        )


class LLMProviderInterface(ABC):
    """Interface for LLM providers."""
    
    @abstractmethod
    def create_llm(self, config: LLMConfig) -> BaseChatModel:
        """Create and return an LLM model instance."""
        pass


class GoogleProvider(LLMProviderInterface):
    """Google Gemini LLM provider implementation."""
    
    def create_llm(self, config: LLMConfig) -> BaseChatModel:
        """Create Google Gemini LLM."""
        try:
            settings = GenericAPISettings()
            api_key = settings.get_api_key("google").get_secret_value()
            
            logger.info(f"Loading Google Gemini model: {config.model_name}")
            return ChatGoogleGenerativeAI(
                model=config.model_name,
                temperature=config.temperature,
                max_tokens=config.max_tokens,
                timeout=config.timeout,
                max_retries=config.max_retries,
                disable_streaming=config.disable_streaming,
                api_key=api_key,
                **config.extra_kwargs
            )
        except ValueError as e:
            logger.error(f"API key not found for Google: {str(e)}")
            raise RuntimeError(f"Google API key not configured: {str(e)}") from e
        except Exception as e:
            logger.error(f"Failed to load Google Gemini model {config.model_name}: {str(e)}")
            raise RuntimeError(f"Failed to initialize Google Gemini LLM: {str(e)}") from e


class OpenAIProvider(LLMProviderInterface):
    """OpenAI LLM provider implementation."""
    
    def create_llm(self, config: LLMConfig) -> BaseChatModel:
        """Create OpenAI LLM."""
        try:
            from langchain_openai import ChatOpenAI
            
            settings = GenericAPISettings()
            api_key = settings.get_api_key("openai").get_secret_value()
            
            logger.info(f"Loading OpenAI model: {config.model_name}")
            return ChatOpenAI(
                model_name=config.model_name,
                temperature=config.temperature,
                max_tokens=config.max_tokens,
                timeout=config.timeout,
                max_retries=config.max_retries,
                api_key=api_key,
                **config.extra_kwargs
            )
        except ImportError:
            logger.error("langchain_openai not installed. Install it with: pip install langchain-openai")
            raise RuntimeError("OpenAI provider requires langchain-openai package") from None
        except ValueError as e:
            logger.error(f"API key not found for OpenAI: {str(e)}")
            raise RuntimeError(f"OpenAI API key not configured: {str(e)}") from e
        except Exception as e:
            logger.error(f"Failed to load OpenAI model {config.model_name}: {str(e)}")
            raise RuntimeError(f"Failed to initialize OpenAI LLM: {str(e)}") from e


class LLMModelManager:
    """
    Singleton manager for LLM models.
    
    Ensures only one instance of each model configuration is loaded,
    reducing memory usage and improving performance.
    
    Usage:
        # New style (recommended)
        manager = LLMModelManager(config=LLMConfig.from_env())
        
        # Old style (backward compatible)
        manager = LLMModelManager()
        
        # Explicit configuration
        config = LLMConfig(provider=LLMProvider.GOOGLE, model_name="gemini-2.0-flash-exp")
        manager = LLMModelManager(config=config)
    """
    
    _instances: Dict[str, "LLMModelManager"] = {}
    _lock = threading.Lock()
    
    def __new__(
        cls,
        config: Optional[LLMConfig] = None,
        **kwargs
    ):
        """Create or return existing instance based on configuration."""
        # Handle backward compatibility - if no config provided, use defaults
        if config is None:
            config = LLMConfig.from_env()
        
        # Create a unique key for this configuration
        config_key = f"{config.provider.value}:{config.model_name}:{config.temperature}"
        
        if config_key not in cls._instances:
            with cls._lock:
                # Double-check locking pattern - CRITICAL for thread safety
                if config_key not in cls._instances:
                    instance = super(LLMModelManager, cls).__new__(cls)
                    instance._config = config
                    instance._model: Optional[BaseChatModel] = None
                    instance._initialized = False
                    instance._init_lock = threading.Lock()
                    cls._instances[config_key] = instance
                    logger.info(f"Created new LLMModelManager instance for {config_key}")
        
        return cls._instances[config_key]
    
    def __init__(self, config: Optional[LLMConfig] = None, **kwargs):
        """Initialize the manager (only called once per instance)."""
        if not hasattr(self, "_initialized"):
            # Config is already set in __new__, just ensure it exists
            if not hasattr(self, "_config"):
                self._config = config or LLMConfig.from_env()
            
            self._model: Optional[BaseChatModel] = None
            self._initialized = False
            self._init_lock = threading.Lock()
    
    def _get_provider(self) -> LLMProviderInterface:
        """Get the appropriate provider implementation."""
        providers = {
            LLMProvider.GOOGLE: GoogleProvider(),
            LLMProvider.OPENAI: OpenAIProvider(),
        }
        
        provider = providers.get(self._config.provider)
        if provider is None:
            raise ValueError(f"Unsupported LLM provider: {self._config.provider}")
        
        return provider
    
    def load_model(self) -> BaseChatModel:
        """Load LLM model (thread-safe, lazy loading)."""
        if self._model is not None:
            return self._model
        
        with self._init_lock:
            # Double-check locking
            if self._model is not None:
                return self._model
            
            logger.info(f"Initializing LLM: {self._config.provider.value} - {self._config.model_name}")
            provider = self._get_provider()
            self._model = provider.create_llm(self._config)
            self._initialized = True
            logger.info("LLM initialized successfully")
            
            return self._model
    
    def get_model(self) -> BaseChatModel:
        """Get LLM model instance (lazy loads if needed)."""
        if not self._initialized:
            return self.load_model()
        return self._model
    
    def reload(self) -> BaseChatModel:
        """Force reload of LLM model."""
        with self._init_lock:
            logger.info("Reloading LLM model...")
            self._model = None
            self._initialized = False
            return self.load_model()
    
    @property
    def is_loaded(self) -> bool:
        """Check if model is loaded."""
        return self._model is not None
    
    @property
    def config(self) -> LLMConfig:
        """Get current configuration."""
        return self._config


# Convenience function for quick access
def get_llm_model(
    provider: Optional[Literal["google", "openai"]] = None,
    model_name: Optional[str] = None,
    temperature: Optional[float] = None
) -> BaseChatModel:
    """
    Convenience function to get LLM model.
    
    Args:
        provider: LLM provider ("google" or "openai")
        model_name: Model name (optional, uses defaults if not provided)
        temperature: Temperature setting (optional)
    
    Returns:
        BaseChatModel instance
    """
    config_kwargs = {}
    if provider:
        config_kwargs["provider"] = LLMProvider(provider)
    if model_name:
        config_kwargs["model_name"] = model_name
    if temperature is not None:
        config_kwargs["temperature"] = temperature
    
    config = LLMConfig(**config_kwargs) if config_kwargs else LLMConfig.from_env()
    manager = LLMModelManager(config)
    return manager.get_model()
