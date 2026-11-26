import os
import time
import logging
import re
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from llm.request_metrics import measure_llm_call

# ==========================================================
# Environment Configuration (API Only)
# ==========================================================

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"

load_dotenv(ENV_FILE, override=True)

logger = logging.getLogger(__name__)

API_KEY = (
    os.getenv("OPENROUTER_API_KEY")
    or os.getenv("GROQ_API_KEY")
    or os.getenv("OPENAI_API_KEY")
    or ""
).strip().strip('"').strip("'")

if not API_KEY:
    raise RuntimeError(
        "LLM API Key was not found. Please set OPENROUTER_API_KEY or GROQ_API_KEY in backend/.env"
    )

API_BASE_URL = (
    os.getenv("OPENROUTER_BASE_URL")
    or os.getenv("GROQ_BASE_URL")
    or os.getenv("OPENAI_BASE_URL")
    or "https://api.groq.com/openai/v1"
).strip().strip('"').strip("'").rstrip("/")

# Auto-correct if OpenRouter API key is used with Groq base URL
if API_KEY.startswith("sk-or-") and "groq.com" in API_BASE_URL:
    API_BASE_URL = "https://openrouter.ai/api/v1"

MODEL_NAME = (
    os.getenv("OPENROUTER_MODEL")
    or os.getenv("GROQ_MODEL")
    or os.getenv("QWEN_MODEL")
    or "qwen/qwen3.8-27b"
).strip().strip('"').strip("'")

_raw_max_tokens = (
    os.getenv("OPENROUTER_MAX_TOKENS")
    or os.getenv("GROQ_MAX_TOKENS")
    or "3000"
).strip().strip('"').strip("'")

try:
    DEFAULT_MAX_TOKENS = min(int(_raw_max_tokens), 4096)
except ValueError:
    DEFAULT_MAX_TOKENS = 3000

logger.info(
    "QwenService initialized in API-only mode: base_url=%s, model=%s",
    API_BASE_URL,
    MODEL_NAME,
)

# ==========================================================
# API Client Initialization
# ==========================================================

def _create_openai_client(base_url: str, api_key: str) -> OpenAI:
    return OpenAI(
        base_url=base_url,
        api_key=api_key,
        timeout=30.0,
        max_retries=0,
    )

client = _create_openai_client(API_BASE_URL, API_KEY)


# ==========================================================
# Qwen API Service
# ==========================================================

class QwenService:
    """
    Hosted Groq/OpenRouter LLM API service for Sakthi Sugars AI Assistant.
    Executes all intent extraction, SQL generation, and answer synthesis via cloud API.
    """

    def __init__(
        self,
        model_name: str | None = None,
        max_tokens: int | None = None,
    ):
        self.model = model_name or MODEL_NAME
        self.default_max_tokens = (
            max_tokens
            if max_tokens is not None
            else DEFAULT_MAX_TOKENS
        )
        self.client = client
        self._cached_api_key = API_KEY

    def _get_client(self) -> OpenAI:
        """Dynamically reload API key from .env if updated without requiring server restart."""
        try:
            load_dotenv(ENV_FILE, override=True)
            current_key = (
                os.getenv("OPENROUTER_API_KEY")
                or os.getenv("GROQ_API_KEY")
                or os.getenv("OPENAI_API_KEY")
                or ""
            ).strip().strip('"').strip("'")
            if current_key and current_key != self._cached_api_key:
                logger.info("Detected updated LLM API key in .env; refreshing client.")
                self._cached_api_key = current_key
                self.client = _create_openai_client(API_BASE_URL, current_key)
        except Exception:
            pass
        return self.client

    def _get_models_to_try(self) -> list[str]:
        """Return priority list of models to try, including instant fallbacks on Groq."""
        models = [self.model]
        if "groq.com" in API_BASE_URL.lower():
            for fallback in ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]:
                if fallback not in models:
                    models.append(fallback)
        return models

    def _call_with_retry(
        self,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int,
        max_retries: int = 2,
    ) -> str:
        models_to_try = self._get_models_to_try()
        last_error = None
        active_client = self._get_client()

        for model_idx, current_model in enumerate(models_to_try):
            is_last_model = (model_idx == len(models_to_try) - 1)
            model_attempts = max_retries if model_idx == 0 else 1

            for attempt in range(model_attempts):
                try:
                    logger.info(
                        "Calling LLM API model '%s' at %s (model %d/%d, attempt %d/%d)",
                        current_model,
                        API_BASE_URL,
                        model_idx + 1,
                        len(models_to_try),
                        attempt + 1,
                        model_attempts,
                    )

                    eff_max_tokens = max(max_tokens, 1500) if "gpt-oss" in current_model.lower() else max_tokens

                    create_kwargs = {
                        "model": current_model,
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": eff_max_tokens,
                    }
                    if "openrouter" in API_BASE_URL.lower() and "qwen" in current_model.lower():
                        create_kwargs["extra_body"] = {"reasoning": {"effort": "none"}}

                    try:
                        with measure_llm_call():
                            response = active_client.chat.completions.create(**create_kwargs)
                    except Exception as call_err:
                        err_text = str(call_err).lower()
                        if "extra_body" in create_kwargs and ("reasoning" in err_text or "400" in err_text):
                            create_kwargs.pop("extra_body", None)
                            with measure_llm_call():
                                response = active_client.chat.completions.create(**create_kwargs)
                        elif any(k in err_text for k in ["401", "unauthorized", "invalid api key", "expired_api_key"]):
                            logger.error("LLM API authentication error: %s", call_err)
                            raise RuntimeError(
                                "Groq API key is expired or invalid. Please check OPENROUTER_API_KEY in backend/.env."
                            ) from call_err
                        elif "402" in err_text or "credits" in err_text:
                            logger.error("LLM provider credit or quota error: %s", call_err)
                            raise RuntimeError(
                                f"LLM provider reported insufficient credits or quota for '{current_model}'."
                            ) from call_err
                        else:
                            raise call_err

                    choice = response.choices[0]
                    content = choice.message.content or ""
                    # Fallback: if content is empty but reasoning contains response, use reasoning text
                    if not content.strip() and getattr(choice.message, "reasoning", None):
                        content = str(choice.message.reasoning).strip()

                    if getattr(choice, "finish_reason", None) == "length":
                        logger.warning("LLM API response truncated: finish_reason is 'length'.")
                        if eff_max_tokens < 3500 and attempt < model_attempts - 1:
                            eff_max_tokens = min(eff_max_tokens * 2, 4096)
                            continue

                    if content.strip():
                        return content.strip()

                    raise RuntimeError(f"LLM API model '{current_model}' returned an empty response.")

                except Exception as exc:
                    last_error = exc
                    err_str = str(exc).lower()

                    if any(k in err_str for k in ["invalid api key", "expired_api_key", "401"]):
                        raise

                    is_daily = any(k in err_str for k in ["tokens per day", "tpd", "requests per day", "rpd", "daily limit", "daily quota"])
                    is_rate_limit = any(k in err_str for k in ["429", "rate", "itpm", "tokens per minute", "limit"])

                    if is_daily:
                        if not is_last_model:
                            logger.warning(
                                "Model '%s' daily quota limit reached. Instantly switching to fallback model '%s'...",
                                current_model,
                                models_to_try[model_idx + 1],
                            )
                            break
                        else:
                            clean_match = re.search(r"try again in [^.]+\.", str(exc), re.IGNORECASE)
                            wait_hint = f" ({clean_match.group(0)})" if clean_match else ""
                            raise RuntimeError(
                                f"Groq API daily token quota reached{wait_hint}. Please try again later or provide a new API key in backend/.env."
                            ) from exc

                    if is_rate_limit:
                        wait_match = re.search(r"try again in (?:(\d+)m)?(\d+(?:\.\d+)?)s", str(exc), re.IGNORECASE)
                        mins = int(wait_match.group(1)) if (wait_match and wait_match.group(1)) else 0
                        secs = float(wait_match.group(2)) if wait_match else 0
                        tot_seconds = mins * 60 + secs

                        if (mins > 0 or tot_seconds > 5.0) and not is_last_model:
                            logger.warning(
                                "Model '%s' rate limit requires %.1fs wait; switching immediately to fallback '%s'...",
                                current_model,
                                tot_seconds,
                                models_to_try[model_idx + 1],
                            )
                            break

                        if attempt < model_attempts - 1:
                            sleep_time = min(tot_seconds if tot_seconds > 0 else 1.5, 3.0)
                            logger.info("Short rate limit spike. Backing off for %.1fs...", sleep_time)
                            time.sleep(sleep_time)
                            continue
                        elif not is_last_model:
                            break

                    is_payload_too_large = "413" in err_str or "request too large" in err_str
                    if is_payload_too_large:
                        if not is_last_model:
                            break
                        raise

                    is_credit_error = "402" in err_str or "credit" in err_str
                    if is_credit_error:
                        if not is_last_model:
                            break
                        raise

        raise RuntimeError(
            f"Failed to generate response using LLM API. Last error: {last_error}"
        ) from last_error

    def chat(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.1,
        max_tokens: int | None = None,
    ) -> str:
        """
        Send a single prompt to the LLM API.
        """
        messages: list[dict[str, str]] = []

        if system_prompt:
            messages.append({
                "role": "system",
                "content": system_prompt,
            })

        messages.append({
            "role": "user",
            "content": prompt,
        })

        tokens = (
            max_tokens
            if max_tokens is not None
            else self.default_max_tokens
        )

        return self._call_with_retry(
            messages=messages,
            temperature=temperature,
            max_tokens=tokens,
        )

    def chat_messages(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int | None = None,
    ) -> str:
        """
        Send multi-turn chat messages to the LLM API.
        """
        tokens = (
            max_tokens
            if max_tokens is not None
            else self.default_max_tokens
        )

        return self._call_with_retry(
            messages=messages,
            temperature=temperature,
            max_tokens=tokens,
        )


# ==========================================================
# Default Service and Helper
# ==========================================================

_default_service = QwenService()
qwen_service = _default_service


def ask_qwen(prompt: str) -> str:
    """
    Direct helper for querying the LLM API.
    """
    return _default_service.chat(prompt)