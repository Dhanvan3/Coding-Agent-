"""LLM factory with optional mock fallback."""

import logging

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from cad_config.settings import get_settings

logger = logging.getLogger(__name__)


class MockChatModel(BaseChatModel):
    """Deterministic fallback when no API key is configured."""

    @property
    def _llm_type(self) -> str:
        return "mock"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        last = messages[-1].content if messages else ""
        text = (
            f"[mock-llm] Processed request ({len(str(last))} chars). "
            "Set ANTHROPIC_API_KEY for real completions."
        )
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text))])

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        return self._generate(messages, stop, run_manager, **kwargs)


def get_chat_model() -> BaseChatModel:
    settings = get_settings()
    if settings.anthropic_api_key:
        logger.info("Using Anthropic model %s", settings.anthropic_model)
        return ChatAnthropic(
            model=settings.anthropic_model,
            api_key=settings.anthropic_api_key,
            temperature=0,
        )
    logger.warning("ANTHROPIC_API_KEY not set; using mock LLM")
    return MockChatModel()
