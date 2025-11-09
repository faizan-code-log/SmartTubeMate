from dotenv import load_dotenv
import threading
from langchain_google_genai import ChatGoogleGenerativeAI
from app.modules.configs.APIKeyManager import GenericAPISettings

load_dotenv()


class LLMModelManager:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            with cls._lock:
                cls._instance = super(LLMModelManager, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, "_initialized"):
            self._model = None
            self.initialize_model()
            self._initialized = True

    def initialize_model(self):
        try:
            settings = GenericAPISettings()
            self._model = ChatGoogleGenerativeAI(
                model="gemini-1.5-flash",
                temperature=0,
                max_tokens=None,
                timeout=None,
                max_retries=2,
                disable_streaming=False,
                api_key=settings.get_api_key("google").get_secret_value(),
            )
        except Exception as e:
            print(f"Failed to initialize Gemini model: {str(e)}")

    def get_model(self):
        if not self._model:
            raise RuntimeError("Model has not been initialized.")
        return self._model
