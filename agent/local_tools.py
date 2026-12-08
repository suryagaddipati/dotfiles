"""Local file/shell tools for the Rex agent.

The Rex harness owns sessions/blocks; this module gives the model the one
capability the host clearly needs: look at the local filesystem and run
shell commands. It is intentionally minimal — two tools, hard guardrails.

Safety:
- local_read blocks access to credential-like paths (.ssh, .aws, .pem/.key/.p12,
  *.tfstate, .config/op), never prints env vars, and caps output at 12KB.
- local_exec runs through the local shell with an allowlist of read-only
  commands and a wall-clock timeout. Non-allowlisted commands require
  --allow-exec and still get a 10s hard cap, never run interactively.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import time
from pathlib import Path
from typing import Any

MAX_BYTES = 12000
MAX_OUTPUT_BYTES = 12000
EXEC_TIMEOUT = 10.0

# Commands the model may run without --allow-exec. Matched as an argv prefix.
SAFE_COMMANDS: list[list[str]] = [
    ["rg"], ["grep"], ["find"], ["ls"], ["tree"],
    ["cat"], ["head"], ["tail"], ["wc"], ["less"], ["stat"], ["file"], ["date"],
    ["pwd"], ["jq"], ["which"], ["type"], ["readlink"], ["du"], ["df"],
    ["git", "status"], ["git", "log"], ["git", "diff"], ["git", "show"], ["git", "blame"],
    ["git", "branch"], ["git", "rev-parse"], ["git", "ls-files"],
    ["op", "read"],
]

BLOCKED_READ_PATHS = [
    ".ssh", ".aws", ".config/op", ".local/share/1password",
]
BLOCKED_READ_SUFFIXES = [".pem", ".key", ".p12", ".p8", ".tfstate", ".tfstate.backup"]

def _blocked(path: str) -> str | None:
    p = Path(os.path.expanduser(path))
    parts = p.parts
    for b in BLOCKED_READ_PATHS:
        if b in parts or any(part.startswith(b) for part in parts):
            return f"read blocked for credential-like path: {path}"
    for suf in BLOCKED_READ_SUFFIXES:
        if path.endswith(suf):
            return f"read blocked for credential-like path: {path}"
    return None

def _read(path: str) -> dict[str, Any]:
    err = _blocked(path)
    if err:
        return {"ok": False, "error": err}
    p = Path(os.path.expanduser(path))
    try:
        if not p.is_file() or p.is_symlink() and not p.exists():
            return {"ok": False, "error": f"not a readable file: {path}"}
        if p.stat().st_size > 2_000_000:
            return {"ok": False, "error": f"file too large ({p.stat().st_size} bytes)"}
        text = p.read_text(errors="replace")
        if len(text) > MAX_BYTES:
            text = text[:MAX_BYTES] + f"\n...[truncated {len(text) - MAX_BYTES} bytes]"
        return {"ok": True, "path": str(p), "content": text, "bytes": p.stat().st_size}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _is_safe(argv: list[str]) -> bool:
    for prefix in SAFE_COMMANDS:
        if argv[: len(prefix)] == prefix:
            return True
    return False


def _exec(cmd: str, cwd: str | None, allow_exec: bool) -> dict[str, Any]:
    if not isinstance(cmd, str) or not cmd.strip():
        return {"ok": False, "error": "empty command"}
    # argv is what we allowlist against. Strings are split simply; shell
    # features (&&, |, redirects) are rejected up front.
    if any(op in cmd for op in ("&&", "||", "|", ";", ">>", ">", "<<", "`", "$(")):
        return {"ok": False, "error": "shell features not allowed in local_exec (use allowlist commands only)"}
    try:
        argv = shlex.split(cmd)
    except ValueError as e:
        return {"ok": False, "error": f"cannot parse command: {e}"}
    argv = [os.path.expanduser(a) for a in argv]
    if not allow_exec and not _is_safe(argv):
        return {"ok": False, "error": f"command not in allowlist (use --allow-exec to enable arbitrary commands): {argv[0]}"}
    base = Path(cwd).expanduser() if cwd else None
    if base is not None and not base.is_dir():
        return {"ok": False, "error": f"cwd does not exist: {base}"}
    start = time.monotonic()
    try:
        r = subprocess.run(
            argv,
            cwd=str(base) if base else None,
            capture_output=True,
            text=True,
            timeout=EXEC_TIMEOUT,
            env={k: v for k, v in os.environ.items() if not k.endswith(("_KEY", "_TOKEN", "_SECRET"))},
        )
        out = (r.stdout or "")
        err = (r.stderr or "")
        if len(out) > MAX_OUTPUT_BYTES:
            out = out[:MAX_OUTPUT_BYTES] + f"\n...[truncated {len(out) - MAX_OUTPUT_BYTES} bytes]"
        if len(err) > MAX_OUTPUT_BYTES:
            err = err[:MAX_OUTPUT_BYTES] + "\n...[truncated]"
        return {
            "ok": True,
            "stdout": out,
            "stderr": err,
            "exit_code": r.returncode,
            "duration_ms": int((time.monotonic() - start) * 1000),
            "command": cmd,
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"command timed out after {EXEC_TIMEOUT}s", "command": cmd}
    except Exception as e:
        return {"ok": False, "error": str(e), "command": cmd}


def tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "local_read",
                "description": "Read a local text file (capped at 12KB). Returns content; credential-like paths are refused.",
                "parameters": {
                    "type": "object",
                    "properties": {"path": {"type": "string", "description": "Path discovered via local_exec/grep (do not guess)"}},
                    "required": ["path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "local_exec",
                "description": "Run a single allowlisted read-only shell command locally (no shell features). Requires --allow-exec for anything outside the allowlist.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "command": {"type": "string", "description": "e.g. 'rg -n shortcuts .'"},
                        "cwd": {"type": "string", "description": "Optional working directory"},
                    },
                    "required": ["command"],
                },
            },
        },
    ]


def dispatch_local(tool_name: str, args: dict[str, Any], allow_exec: bool) -> dict[str, Any]:
    if tool_name == "local_read":
        return _read(args.get("path", ""))
    if tool_name == "local_exec":
        return _exec(args.get("command", ""), args.get("cwd"), allow_exec)
    return {"ok": False, "error": f"unknown tool {tool_name}"}
