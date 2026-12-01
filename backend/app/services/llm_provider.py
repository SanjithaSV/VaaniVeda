import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

import httpx

from app.config import is_api_key_set, settings

logger = logging.getLogger("vaaniveda.llm")

SUPPORTED_LLM_PROVIDERS = ("auto", "gemini", "openai", "groq", "ollama", "local_nlp")


class LLMConfigurationError(RuntimeError):
    """Raised when a requested LLM provider is misconfigured or missing required API keys."""


@dataclass
class LLMValidationResult:
    configured_provider: str
    active_provider: str
    is_valid: bool
    external_configured: bool
    message: Optional[str]
    available_providers: Dict[str, bool]


def redact_secrets(text: str) -> str:
    """Scrubs any configured API keys or bearer tokens from strings before logging or returning errors."""
    if not text:
        return text
    redacted = text
    for secret in settings.get_secret_values():
        if secret in redacted:
            redacted = redacted.replace(secret, "[REDACTED]")
    # Also redact common key patterns in query strings or auth headers
    redacted = re.sub(r"(key=)[^&\s\"']+", r"\1[REDACTED]", redacted, flags=re.IGNORECASE)
    redacted = re.sub(r"(Bearer\s+)[^\s\"']+", r"\1[REDACTED]", redacted, flags=re.IGNORECASE)
    redacted = re.sub(r"\b(sk-|gsk_|AIza)[A-Za-z0-9_\-]{8,}\b", "[REDACTED]", redacted)
    return redacted


def validate_llm_configuration() -> LLMValidationResult:
    """
    Validates LLM_PROVIDER and API key availability.
    Never exposes or logs actual API key values — only boolean presence and safe messages.
    """
    configured = (settings.llm_provider or "auto").lower().strip()
    availability = {
        "gemini": is_api_key_set(settings.gemini_api_key),
        "openai": is_api_key_set(settings.openai_api_key),
        "groq": is_api_key_set(settings.groq_api_key),
        "ollama": bool(settings.ollama_base_url.strip()),
        "local_nlp": True,
    }

    if configured not in SUPPORTED_LLM_PROVIDERS:
        return LLMValidationResult(
            configured_provider=configured,
            active_provider="local_nlp",
            is_valid=False,
            external_configured=False,
            message=(
                f"Invalid LLM_PROVIDER='{configured}' in backend/.env. "
                f"Supported values: {', '.join(SUPPORTED_LLM_PROVIDERS)}. Falling back to local_nlp."
            ),
            available_providers=availability,
        )

    if configured == "local_nlp":
        return LLMValidationResult(
            configured_provider=configured,
            active_provider="local_nlp",
            is_valid=True,
            external_configured=False,
            message="Using deterministic local Hinglish/Tamil-English clinical NLP pipeline (no external API key required).",
            available_providers=availability,
        )

    if configured == "gemini":
        if availability["gemini"]:
            return LLMValidationResult(
                configured_provider=configured,
                active_provider=f"gemini:{settings.gemini_model}",
                is_valid=True,
                external_configured=True,
                message=None,
                available_providers=availability,
            )
        return LLMValidationResult(
            configured_provider=configured,
            active_provider="local_nlp",
            is_valid=False,
            external_configured=False,
            message="LLM_PROVIDER is set to 'gemini', but GEMINI_API_KEY is missing or invalid in backend/.env.",
            available_providers=availability,
        )

    if configured == "openai":
        if availability["openai"]:
            return LLMValidationResult(
                configured_provider=configured,
                active_provider=f"openai:{settings.openai_model}",
                is_valid=True,
                external_configured=True,
                message=None,
                available_providers=availability,
            )
        return LLMValidationResult(
            configured_provider=configured,
            active_provider="local_nlp",
            is_valid=False,
            external_configured=False,
            message="LLM_PROVIDER is set to 'openai', but OPENAI_API_KEY is missing or invalid in backend/.env.",
            available_providers=availability,
        )

    if configured == "groq":
        if availability["groq"]:
            return LLMValidationResult(
                configured_provider=configured,
                active_provider=f"groq:{settings.groq_model}",
                is_valid=True,
                external_configured=True,
                message=None,
                available_providers=availability,
            )
        return LLMValidationResult(
            configured_provider=configured,
            active_provider="local_nlp",
            is_valid=False,
            external_configured=False,
            message="LLM_PROVIDER is set to 'groq', but GROQ_API_KEY is missing or invalid in backend/.env.",
            available_providers=availability,
        )

    if configured == "ollama":
        return LLMValidationResult(
            configured_provider=configured,
            active_provider=f"ollama:{settings.ollama_model}",
            is_valid=True,
            external_configured=True,
            message=None,
            available_providers=availability,
        )

    # configured == "auto": pick first configured cloud provider (Gemini -> OpenAI -> Groq -> local_nlp)
    if availability["gemini"]:
        return LLMValidationResult(
            configured_provider=configured,
            active_provider=f"gemini:{settings.gemini_model}",
            is_valid=True,
            external_configured=True,
            message=None,
            available_providers=availability,
        )
    if availability["openai"]:
        return LLMValidationResult(
            configured_provider=configured,
            active_provider=f"openai:{settings.openai_model}",
            is_valid=True,
            external_configured=True,
            message=None,
            available_providers=availability,
        )
    if availability["groq"]:
        return LLMValidationResult(
            configured_provider=configured,
            active_provider=f"groq:{settings.groq_model}",
            is_valid=True,
            external_configured=True,
            message=None,
            available_providers=availability,
        )

    return LLMValidationResult(
        configured_provider=configured,
        active_provider="local_nlp",
        is_valid=True,
        external_configured=False,
        message=(
            "No external LLM API key configured (GEMINI_API_KEY, OPENAI_API_KEY, or GROQ_API_KEY). "
            "Running deterministic local clinical NLP extractor offline."
        ),
        available_providers=availability,
    )


def get_llm_status() -> Tuple[str, bool, Optional[str]]:
    """Returns (active_provider_name, external_llm_configured, setup_or_error_message)."""
    res = validate_llm_configuration()
    return res.active_provider, res.external_configured, res.message


def _extract_json_block(raw: str) -> Dict[str, Any]:
    text = raw.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    return json.loads(text)


def call_llm_json(system_prompt: str, user_prompt: str) -> Tuple[Optional[Dict[str, Any]], str, Optional[str]]:
    """
    Calls the configured external LLM (Gemini, OpenAI, Groq, or Ollama) and parses strict JSON.
    Returns (parsed_json_or_none, provider_name, safe_error_message_if_any).
    Never prints or leaks API keys in logs or returned error messages.
    """
    validation = validate_llm_configuration()
    if not validation.is_valid:
        logger.warning("LLM configuration issue: %s", redact_secrets(validation.message or ""))
        return None, "local_nlp", validation.message

    if not validation.external_configured:
        return None, "local_nlp", None

    provider = validation.active_provider
    try:
        if provider.startswith("gemini:"):
            raw = _call_gemini(system_prompt, user_prompt)
            return _extract_json_block(raw), provider, None

        if provider.startswith("openai:"):
            raw = _call_openai(system_prompt, user_prompt)
            return _extract_json_block(raw), provider, None

        if provider.startswith("groq:"):
            raw = _call_groq(system_prompt, user_prompt)
            return _extract_json_block(raw), provider, None

        if provider.startswith("ollama:"):
            raw = _call_ollama(system_prompt, user_prompt)
            return _extract_json_block(raw), provider, None
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        if code in (401, 403):
            msg = f"Authentication failed for {provider} (HTTP {code}): API key is invalid or unauthorized. Check backend/.env."
        elif code == 429:
            msg = f"Rate limit or quota exceeded for {provider} (HTTP 429)."
        else:
            msg = f"External LLM provider {provider} returned HTTP {code}."
        logger.warning("%s", redact_secrets(msg))
        return None, provider, msg
    except json.JSONDecodeError as exc:
        msg = f"LLM ({provider}) returned malformed JSON output: {exc}"
        logger.warning("%s", redact_secrets(msg))
        return None, provider, msg
    except Exception as exc:
        safe_exc = redact_secrets(str(exc))
        msg = f"External LLM request failed ({provider}): {safe_exc}"
        logger.warning("%s", msg)
        return None, provider, msg

    return None, "local_nlp", None


def _call_gemini(system_prompt: str, user_prompt: str) -> str:
    # Pass Gemini API key via x-goog-api-key header (never in URL query string)
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    headers = {
        "x-goog-api-key": settings.gemini_api_key.strip(),
        "Content-Type": "application/json",
    }
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }
    with httpx.Client(timeout=httpx.Timeout(30.0, connect=5.0)) as client:
        resp = client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]


def _call_openai(system_prompt: str, user_prompt: str) -> str:
    headers = {
        "Authorization": f"Bearer {settings.openai_api_key.strip()}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.openai_model,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    with httpx.Client(timeout=httpx.Timeout(30.0, connect=5.0)) as client:
        resp = client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


def _call_groq(system_prompt: str, user_prompt: str) -> str:
    headers = {
        "Authorization": f"Bearer {settings.groq_api_key.strip()}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.groq_model,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    with httpx.Client(timeout=httpx.Timeout(30.0, connect=5.0)) as client:
        resp = client.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload)
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


def _call_ollama(system_prompt: str, user_prompt: str) -> str:
    url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
    payload = {
        "model": settings.ollama_model,
        "stream": False,
        "format": "json",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    with httpx.Client(timeout=httpx.Timeout(60.0, connect=5.0)) as client:
        resp = client.post(url, json=payload)
        resp.raise_for_status()
        return resp.json()["message"]["content"]
