"""Optional LLM layer for the investigative copilot (Gemini and Groq), off unless explicitly enabled.

The model never writes or runs SQL and never sees more than the already-retrieved, minimised facts. It may only
rephrase an answer or annotate graph nodes. Every reply is validated (JSON shape, length, no safety claims, no
numbers that were not in the facts); on any failure the caller keeps the deterministic answer, so the copilot
works identically with no key.

Config (environment only; keys are never stored in files and are never logged):
  COPILOT_LLM_ENABLED=true|false          (default false)
  COPILOT_LLM_PROVIDERS=gemini,groq       (order tried)
  GEMINI_API_KEY / GEMINI_API_KEY_1..N,  GEMINI_MODELS=csv
  GROQ_API_KEY   / GROQ_API_KEY_1..N,    GROQ_MODELS=csv
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time

import httpx

logger = logging.getLogger("sfic.copilot.llm")

TIMEOUT = 45.0
TOTAL_DEADLINE = 20.0   # seconds for one request across every provider, key and model together
DEFAULT_MODELS = {
    "gemini": ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"],
    # Checked against Groq's live /models list and deprecation page on 2026-11-01: the Llama 3.x
    # models are scheduled for shutdown and no longer listed; the gpt-oss pair are production
    # models and are the replacement Groq itself names.
    "groq": ["openai/gpt-oss-120b", "openai/gpt-oss-20b"],
}
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
COOLDOWN = {"rate": 60.0, "auth": 3600.0, "server": 20.0}
BANNED = re.compile(r"\b(is|are|looks?|seems?|appears?|completely|totally|100%)\s+(safe|legitimate|genuine|trustworthy)\b", re.I)

_lock = threading.Lock()
_cooldown: dict[tuple, float] = {}
_usage: dict[str, dict] = {}


def enabled() -> bool:
    return os.environ.get("COPILOT_LLM_ENABLED", "").strip().lower() in ("1", "true", "yes") and bool(providers())


def keys(provider: str) -> list[str]:
    name = provider.upper()
    found = [os.environ.get(f"{name}_API_KEY", "")] + [os.environ.get(f"{name}_API_KEY_{i}", "") for i in range(1, 21)]
    return list(dict.fromkeys(k.strip() for k in found if k and k.strip()))


def providers() -> list[str]:
    order = [p.strip().lower() for p in os.environ.get("COPILOT_LLM_PROVIDERS", "gemini,groq").split(",")]
    return [p for p in order if p in DEFAULT_MODELS and keys(p)]


def models(provider: str) -> list[str]:
    configured = [m.strip() for m in os.environ.get(f"{provider.upper()}_MODELS", "").split(",") if m.strip()]
    return configured or DEFAULT_MODELS[provider]


def status() -> dict:
    with _lock:
        usage = {k: dict(v) for k, v in _usage.items()}
    return {"enabled": enabled(), "configured": {p: len(keys(p)) for p in DEFAULT_MODELS}, "order": providers(), "usage": usage}


def reset_for_tests() -> None:
    with _lock:
        _cooldown.clear()
        _usage.clear()


def _post(url: str, headers: dict, body: dict, timeout: float) -> httpx.Response:
    """The only network call. Tests replace this."""
    return httpx.post(url, headers=headers, json=body, timeout=timeout)


def _extract_json(text: str) -> dict | None:
    text = re.sub(r"^```(?:json)?|```$", "", (text or "").strip(), flags=re.M).strip()
    try:
        value = json.loads(text)
    except ValueError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            return None
        try:
            value = json.loads(match.group())
        except ValueError:
            return None
    return value if isinstance(value, dict) else None


def _request(provider: str, key: str, model: str, system: str, user: str, temperature: float):
    if provider == "gemini":
        url = GEMINI_URL.format(model=model)
        headers = {"x-goog-api-key": key, "Content-Type": "application/json"}
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": {"temperature": temperature, "responseMimeType": "application/json", "maxOutputTokens": 2048}}
    else:
        url = GROQ_URL
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        body = {"model": model, "temperature": temperature, "max_tokens": 2048, "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    return url, headers, body


def _read(provider: str, data: dict) -> tuple[str, int, int]:
    if provider == "gemini":
        parts = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])
        meta = data.get("usageMetadata") or {}
        return parts[0].get("text", ""), int(meta.get("promptTokenCount", 0)), int(meta.get("candidatesTokenCount", 0))
    usage = data.get("usage") or {}
    return (((data.get("choices") or [{}])[0].get("message") or {}).get("content", ""),
            int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)))


def _usable(ident: tuple) -> bool:
    with _lock:
        return _cooldown.get(ident, 0.0) <= time.monotonic()


def _cool(ident: tuple, kind: str, seconds: float | None = None) -> None:
    with _lock:
        _cooldown[ident] = time.monotonic() + (seconds if seconds is not None else COOLDOWN[kind])


def generate_json(system: str, user: str, temperature: float = 0.2) -> tuple[bool, dict | None, dict]:
    """Try each provider, each key, each model, in order, with cooldowns. Returns (ok, parsed, meta)."""
    meta = {"provider": "", "model": "", "key": "", "error": "", "latency_ms": 0}
    if not enabled():
        meta["error"] = "LLM layer disabled or no key configured"
        return False, None, meta
    started = time.monotonic()
    for provider in providers():
        for index, key in enumerate(keys(provider), start=1):
            if not _usable((provider, index, "*")):
                continue
            for model in models(provider):
                ident = (provider, index, model)
                if not _usable(ident):
                    continue
                remaining = TOTAL_DEADLINE - (time.monotonic() - started)
                if remaining <= 0:                       # one request-wide budget: stop trying keys and models
                    meta["error"] = "LLM time budget used; deterministic answer kept"
                    meta["latency_ms"] = int((time.monotonic() - started) * 1000)
                    return False, None, meta
                try:
                    url, headers, body = _request(provider, key, model, system, user, temperature)
                    response = _post(url, headers, body, min(TIMEOUT, remaining))
                except (httpx.TimeoutException, httpx.TransportError) as error:
                    _cool(ident, "server")
                    meta["error"] = f"{provider} {type(error).__name__}"
                    continue
                code = response.status_code
                if code in (401, 403):
                    _cool((provider, index, "*"), "auth")        # a rejected key is skipped for every model
                    meta["error"] = f"{provider} key {index} rejected"
                    break
                if code == 429:
                    wait = response.headers.get("retry-after", "")
                    _cool((provider, index, "*"), "rate", min(float(wait), 300.0) if wait.replace(".", "", 1).isdigit() else None)
                    meta["error"] = f"{provider} key {index} rate limited"
                    break                                          # next key
                if code >= 500 or code == 408:
                    _cool(ident, "server")
                    meta["error"] = f"{provider} HTTP {code}"
                    continue
                if code != 200:
                    _cool(ident, "server")
                    meta["error"] = f"{provider} HTTP {code}"
                    continue
                try:
                    text, tokens_in, tokens_out = _read(provider, response.json())
                except ValueError:
                    meta["error"] = f"{provider} unreadable reply"
                    continue
                parsed = _extract_json(text)
                if parsed is None:
                    meta["error"] = f"{provider} malformed JSON"
                    continue
                with _lock:
                    row = _usage.setdefault(f"{provider}/{model}", {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0})
                    row["calls"] += 1
                    row["prompt_tokens"] += tokens_in
                    row["completion_tokens"] += tokens_out
                meta.update(provider=provider, model=model, key=f"{provider.upper()}_{index}", error="",
                            latency_ms=int((time.monotonic() - started) * 1000))
                return True, parsed, meta
    meta["latency_ms"] = int((time.monotonic() - started) * 1000)
    return False, None, meta


# Certainty about guilt, and permission to skip checks, are things the records can never establish.
OVERCLAIM = re.compile(
    r"\b(prov(?:es?|ed|en)|proof\s+that|mastermind|kingpin|criminals?|guilty|culprits?|offenders?|convicted|"
    r"definitely|certainly|undoubtedly|beyond\s+(?:any\s+)?doubt|"
    r"can\s+(?:safely\s+)?be\s+trusted|(?:safe|fine|ok(?:ay)?)\s+to\s+(?:trust|open|click|use|ignore)|"
    r"(?:you|we)\s+can\s+(?:safely\s+)?(?:trust|ignore|skip)|nothing\s+to\s+worry|no\s+(?:further\s+)?(?:checks?|verification)\s+(?:is\s+|are\s+)?(?:needed|required|necessary)|"
    r"without\s+(?:any\s+)?(?:further\s+)?(?:checks?|verification))\b", re.I)
_LINKISH = re.compile(r"(?:https?://\S+|\b[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.[a-z]{2,}\b)", re.I)


def grounded(text: str, facts: str, limit: int = 1800) -> bool:
    """A model answer is accepted only if it is short, makes no safety claim, makes no claim of guilt or permission to
    skip checks, and every number and every link or domain in it appears in the facts it was given (so it cannot invent
    counts, ids, amounts or addresses). This limits what can slip through; it does not prove each sentence is true,
    which is why the deterministic answer stays available and the facts stay visible next to it."""
    if not isinstance(text, str) or not text.strip() or len(text) > limit or BANNED.search(text) or OVERCLAIM.search(text):
        return False
    allowed = set(re.findall(r"\d+", facts))
    if not all(n in allowed for n in re.findall(r"\d+", text)):
        return False
    folded = facts.casefold()
    return all(link.casefold().rstrip(".,;:") in folded for link in _LINKISH.findall(text))
