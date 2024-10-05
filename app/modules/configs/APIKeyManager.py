import os
from dotenv import load_dotenv
from pydantic import SecretStr
from pydantic_settings import BaseSettings
from typing import Dict

load_dotenv()


class GenericAPISettings(BaseSettings):
    api_keys: Dict[str, SecretStr] = {}

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "allow"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.load_api_keys()

    def load_api_keys(self):
        for key, value in os.environ.items():
            if key.endswith("_API_KEY"):
                self.api_keys[key] = SecretStr(value)

    def get_api_key(self, service_name: str) -> SecretStr:
        env_var_name = f"{service_name.upper()}_API_KEY"
        api_key = self.api_keys.get(env_var_name)
        if api_key:
            return api_key
        else:
            raise ValueError(f"API key for '{service_name}' not found.")
