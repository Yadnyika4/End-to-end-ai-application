"""
services.py
-----------
Business logic layer. Routes call into this module; this module never
touches HTTP concerns (status codes, request parsing) directly.

Contains:
    - LLMService: wraps LangChain + Gemini/OpenAI, implements the
      chat / document-QA / summarization workflows.
    - RateLimiter: a simple in-memory sliding-window limiter per session_id.
"""

import time
from collections import defaultdict, deque
from threading import Lock
from typing import Deque, Dict, Optional

from config import settings, logger
from memory import memory_store
from prompts import CHAT_PROMPT, DOCUMENT_QA_PROMPT, SUMMARY_PROMPTS


class LLMInitializationError(Exception):
    """Raised when the configured LLM provider cannot be initialized (e.g. missing API key)."""


class RateLimitExceededError(Exception):
    """Raised when a session exceeds the allowed number of requests per minute."""


# ---------------------------------------------------------------------------
# Rate limiting
# ---------------------------------------------------------------------------
class RateLimiter:
    """
    Simple in-memory sliding-window rate limiter, keyed by session_id.

    Not suitable for multi-process deployments (use Redis there), but is
    perfectly adequate for a single-process demo / small deployment.
    """

    def __init__(self, max_requests: int = settings.rate_limit_per_minute, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> None:
        """Raise RateLimitExceededError if `key` has exceeded its quota."""
        now = time.time()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > self.window_seconds:
                q.popleft()
            if len(q) >= self.max_requests:
                raise RateLimitExceededError(
                    f"Rate limit exceeded: max {self.max_requests} requests per "
                    f"{self.window_seconds} seconds. Please slow down."
                )
            q.append(now)


rate_limiter = RateLimiter()


# ---------------------------------------------------------------------------
# LLM Service
# ---------------------------------------------------------------------------
class LLMService:
    """
    Wraps whichever LLM provider is configured (Gemini by default, OpenAI as
    an alternative) behind a single, provider-agnostic interface.
    """

    def __init__(self) -> None:
        self.provider = settings.llm_provider
        self.llm = self._build_llm()

    # -- Provider construction -------------------------------------------------
    def _build_llm(self):
        """Instantiate the configured chat model via LangChain."""
        if self.provider == "gemini":
            if not settings.gemini_api_key:
                raise LLMInitializationError(
                    "GEMINI_API_KEY is not set. Add it to your .env file or switch "
                    "LLM_PROVIDER to 'openai'."
                )
            from langchain_google_genai import ChatGoogleGenerativeAI

            logger.info("Initializing Gemini model: %s", settings.gemini_model)
            return ChatGoogleGenerativeAI(
                model=settings.gemini_model,
                google_api_key=settings.gemini_api_key,
                temperature=0.7,
                convert_system_message_to_human=True,
                timeout=30,
            )

        elif self.provider == "openai":
            if not settings.openai_api_key:
                raise LLMInitializationError(
                    "OPENAI_API_KEY is not set. Add it to your .env file or switch "
                    "LLM_PROVIDER to 'gemini'."
                )
            from langchain_openai import ChatOpenAI

            logger.info("Initializing OpenAI model: %s", settings.openai_model)
            return ChatOpenAI(
                model=settings.openai_model,
                api_key=settings.openai_api_key,
                temperature=0.7,
                timeout=30,
            )

        raise LLMInitializationError(f"Unsupported LLM provider: {self.provider}")

    @property
    def model_name(self) -> str:
        return settings.gemini_model if self.provider == "gemini" else settings.openai_model

    # -- Core workflows ----------------------------------------------------------
    def _invoke(self, prompt_text: str) -> str:
        """Send a fully-rendered prompt string to the LLM and return plain text."""
        try:
            result = self.llm.invoke(prompt_text)
            # LangChain chat models return an AIMessage-like object with `.content`
            content = getattr(result, "content", None)
            return (content if content is not None else str(result)).strip()
        except Exception as exc:  # noqa: BLE001
            logger.exception("LLM invocation failed")
            raise RuntimeError(f"LLM invocation failed: {exc}") from exc

    def chat(self, session_id: str, message: str, use_document_context: bool) -> str:
        """
        Run the multi-turn chat workflow:
        User -> Prompt Template -> Conversation Memory -> LLM -> Response.
        """
        history_buffer = memory_store.get_memory_buffer(session_id)

        if use_document_context:
            document_text = memory_store.get_document(session_id)
            if not document_text:
                raise ValueError(
                    "use_document_context was true, but no document has been uploaded for this session."
                )
            # Guard against extremely long documents overflowing context windows.
            context = document_text[:15000]
            prompt_text = DOCUMENT_QA_PROMPT.format(
                context=context, history=history_buffer, question=message
            )
        else:
            prompt_text = CHAT_PROMPT.format(history=history_buffer, input=message)

        reply = self._invoke(prompt_text)
        memory_store.add_turn(session_id, message, reply)
        return reply

    def summarize(self, document_text: str, style: str) -> str:
        """Summarize `document_text` in the requested style."""
        template = SUMMARY_PROMPTS.get(style)
        if template is None:
            raise ValueError(f"Unsupported summary style: {style}")

        # Guard against extremely long documents overflowing context windows.
        truncated = document_text[:20000]
        prompt_text = template.format(document=truncated)
        return self._invoke(prompt_text)


# Lazily-constructed singleton so the app can still start (and report a clear
# error via /health or /chat) even if no API key is configured yet.
_llm_service_instance: Optional[LLMService] = None


def get_llm_service() -> LLMService:
    """Return a lazily-initialized, cached LLMService singleton."""
    global _llm_service_instance
    if _llm_service_instance is None:
        _llm_service_instance = LLMService()
    return _llm_service_instance
