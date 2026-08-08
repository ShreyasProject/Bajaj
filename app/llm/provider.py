"""Pluggable LLM provider abstraction.

Gemini or OpenAI providers can be enabled via environment variables. The default
'MockLLMProvider' returns a deterministic template response so the app works
standalone and token_usage stays zero unless a real provider is configured.
"""
from __future__ import annotations

import math

import structlog

from app.config import get_settings
from app.observability.metrics import metrics

logger = structlog.get_logger(__name__)


class LLMProvider:
    """Interface for LLM-backed conversational explanations."""

    name: str = "base"

    def generate(self, system_prompt: str, user_prompt: str) -> tuple[str, int]:
        """Return (answer_text, tokens_used)."""
        raise NotImplementedError


class MockLLMProvider(LLMProvider):
    name = "mock"

    def generate(self, system_prompt: str, user_prompt: str) -> tuple[str, int]:
        # Return a canned explanation referencing the structured context.
        return (
            "Here is a summary based on your loan account. "
            "For exact figures please refer to the figures shown above.",
            0,
        )


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model

    def generate(self, system_prompt: str, user_prompt: str) -> tuple[str, int]:
        try:
            from openai import OpenAI  # type: ignore

            client = OpenAI(api_key=self.api_key)
            resp = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2,
            )
            answer = resp.choices[0].message.content or ""
            tokens = int(resp.usage.total_tokens) if resp.usage else 0
            return answer, tokens
        except Exception as exc:  # pragma: no cover
            logger.warning("openai_error", reason=str(exc))
            return "Unable to generate a response at the moment.", 0


class GeminiProvider(LLMProvider):
    """Gemini provider using the modern ``google.genai`` SDK.

    Supports both traditional ``AIza...`` API keys and the newer OAuth-style
    ``AQ.`` keys accepted by the ``google.genai`` client. The legacy
    ``google.generativeai`` package is deprecated, so we use ``google.genai``.
    """

    name = "gemini"

    def __init__(self, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model

    def generate(self, system_prompt: str, user_prompt: str) -> tuple[str, int]:
        try:
            from google import genai  # type: ignore

            client = genai.Client(api_key=self.api_key)
            resp = client.models.generate_content(
                model=self.model,
                contents=user_prompt,
                config={
                    "system_instruction": system_prompt,
                    "temperature": 0.2,
                },
            )
            answer = ""
            if resp.candidates:
                parts = resp.candidates[0].content.parts
                answer = "".join(getattr(part, "text", "") or "" for part in parts)
            # Approximate token usage from character length / 4.
            tokens = int(math.ceil(len(answer) / 4))
            return answer, tokens
        except Exception as exc:  # pragma: no cover
            logger.warning("gemini_error", reason=str(exc))
            return "Unable to generate a response at the moment.", 0


def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    provider = settings.llm_provider.lower()
    if provider == "openai" and settings.openai_api_key:
        return OpenAIProvider(settings.openai_api_key, settings.llm_model)
    if provider == "gemini" and settings.gemini_api_key:
        return GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    return MockLLMProvider()

