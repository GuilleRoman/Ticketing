from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    openrouter_api_key: str = Field(..., description="OpenRouter API key")
    openrouter_base_url: str = Field(
        "https://openrouter.ai/api/v1",
        description="OpenRouter API base URL",
    )
    llm_model: str = Field(
        "meta-llama/llama-3.3-70b-instruct:free",
        description="Model ID on OpenRouter",
    )
    max_tokens_classify: int = 1024
    max_tokens_draft: int = 2048
    routing_config_path: str = "routing_config.json"
    webhook_timeout_seconds: int = 10
    log_level: str = "INFO"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
