"""Conversation persistence for the Rex agent."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

STATE_DIR = Path(os.environ.get("REX_AGENT_STATE_DIR", "~/.local/share/rex-agent")).expanduser()


def _path(session_name: str) -> Path:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in session_name)
    return STATE_DIR / f"{safe}.json"


def load(session_name: str) -> list[dict[str, Any]]:
    p = _path(session_name)
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text())
        msgs = data.get("messages")
        if isinstance(msgs, list):
            return msgs
    except Exception:
        pass
    return []


def save(session_name: str, messages: list[dict[str, Any]]) -> None:
    p = _path(session_name)
    p.write_text(json.dumps({"messages": messages}, indent=1))
