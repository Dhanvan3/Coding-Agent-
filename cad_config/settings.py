"""Application settings for coding-agent-D."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-20250514"

    log_level: str = "INFO"
    agent_verbose: bool = True
    log_format: str = "text"
    log_prompts: bool = False

    max_orchestrator_rounds: int = 12

    tracing_enabled: bool = True
    langsmith_api_key: str = ""
    langsmith_project: str = "coding-agent-d"
    langsmith_endpoint: str = "https://api.smith.langchain.com"
    otel_service_name: str = "coding-agent-d"
    otel_exporter_otlp_endpoint: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
