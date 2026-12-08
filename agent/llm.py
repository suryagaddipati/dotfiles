"""Minimal OpenAI-compatible chat-completions client. No SDK, no framework."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


class LLMError(RuntimeError):
    pass


def _config() -> dict[str, str]:
    base = os.environ.get("REX_AGENT_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    key = os.environ.get("REX_AGENT_API_KEY", "")
    model = os.environ.get("REX_AGENT_MODEL", "gpt-4o-mini")
    if not key:
        raise LLMError("REX_AGENT_API_KEY is not set")
    return {"base": base, "key": key, "model": model}


def chat(messages: list[dict[str, Any]],
         tools: list[dict[str, Any]] | None = None,
         model: str | None = None,
         timeout: float = 120.0) -> dict[str, Any]:
    """One chat-completions call. `messages` is OpenAI-style history.

    Returns the raw response dict (choices[0].message).
    """
    cfg = _config()
    body: dict[str, Any] = {
        "model": model or cfg["model"],
        "messages": messages,
        "temperature": 0.2,
    }
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"

    url = f"{cfg['base']}/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {cfg['key']}",
            "Content-Type": "application/json",
            # Cloudflare blocks the default Python urllib user agent.
            "User-Agent": "rex-agent/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:2000]
        raise LLMError(f"LLM API error {e.code}: {detail}") from e
    except urllib.error.URLError as e:
        raise LLMError(f"LLM API unreachable: {e.reason}") from e

    choices = data.get("choices") or []
    if not choices:
        raise LLMError(f"LLM API returned no choices: {json.dumps(data)[:500]}")
    return data
