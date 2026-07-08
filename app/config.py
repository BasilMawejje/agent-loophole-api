"""
Centralized Configuration
Uses pydantic-settings for validated environment variables.
Everything is validated as startup.
"""

from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Literal

# Load .env into os.environ so LangChain/LangSmith SDK can read tracing config
load_dotenv()


class Settings(BaseSettings):
    # LLM Configuration
    openai_api_key: str
    development_primary_model: str = "gemma3:1b"
    development_fallback_model: str = "gemma3:4b"

    production_primary_model: Literal[
        "Qwen/Qwen2.5-0.5B-Instruct", 
        "Qwen/Qwen2.5-1.5B-Instruct",
        "google/gemma-2-2b-it",
        "google/gemma-2-9b-it"
    ] = "Qwen/Qwen2.5-1.5B-Instruct"

    production_fallback_model: Literal[
        "Qwen/Qwen2.5-0.5B-Instruct", 
        "Qwen/Qwen2.5-1.5B-Instruct",
        "google/gemma-2-2b-it",
        "google/gemma-2-9b-it"
    ] = "Qwen/Qwen2.5-0.5B-Instruct"

    # LangSmith
    langsmith_tracing_v2: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "agent-loophole-api"

    # Application
    app_env: str = "development"
    log_level: str = "INFO"
    rate_limit: str = "20/minute"
    cache_ttl_seconds: int = 300
    max_retries: int = 3

    model_config = {"env_file": ".env", "extra": "ignore"}

    # @property is similar to attr_accessor in Ruby. Allows getter and setter decoration of methods
    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance - loaded once, reused everywhere."""
    return Settings()


# settings = Settings()
# print(settings.fallback_model)
