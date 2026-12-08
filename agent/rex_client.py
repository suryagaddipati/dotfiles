"""Thin wrapper around the `rex` CLI for the Rex agent.

Rex is the outer harness: every execution step routes through the
`rex` CLI so the agent inherits the server's auth, session scoping and
block lifecycle semantics. No frameworks; just subprocess + JSON.
"""
from __future__ import annotations

import json
import os
import subprocess
from typing import Any

REX = os.environ.get("REX", "rex")


class RexError(RuntimeError):
    """An error from the Rex server (or from the CLI itself)."""

    def __init__(self, message: str, method: str | None = None):
        super().__init__(message)
        self.method = method


def _run_rex(*argv: str, stdin: str | None = None, timeout: float = 30.0) -> dict[str, Any] | list[Any] | str:
    """Run `rex <argv...>` and return parsed JSON. Raises RexError on failure."""
    cmd = [REX, *argv]
    try:
        proc = subprocess.run(
            cmd,
            input=stdin,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as e:
        raise RexError(f"`rex` CLI not found on PATH ({REX})") from e
    except subprocess.TimeoutExpired as e:
        raise RexError(f"rex call timed out after {timeout}s: {' '.join(argv)}") from e

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RexError(detail or f"rex call failed (exit {proc.returncode}): {' '.join(argv)}")

    out = proc.stdout.strip()
    if not out:
        return {}
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        # Non-JSON output (e.g. plain text) is returned as-is.
        return out


def call(method: str, args: dict[str, Any] | None = None, session: str | None = None,
         timeout: float = 30.0) -> Any:
    """Call a server API method by name. Returns the parsed result."""
    argv = ["api", "call"]
    if session is not None:
        argv += ["-s", session]
    argv.append(method)
    payload = json.dumps(args or {})
    return _run_rex(*argv, payload, timeout=timeout)


def block_method(method: str, args: dict[str, Any], session: str, block_id: str,
                 timeout: float = 30.0) -> Any:
    """Call a method provided by a block (terminal, fs, ...).

    `session` is a label, ID or position that the `rex` CLI resolves via -s.
    """
    argv = ["api", "call", "-s", session, "block.method"]
    payload = json.dumps({"block_id": block_id, "method": method, "args": args})
    return _run_rex(*argv, payload, timeout=timeout)


def describe(method: str) -> Any:
    return _run_rex("api", "describe", method)


def list_methods() -> Any:
    return _run_rex("api", "list", "--json")


def events(session: str | None = None, timeout: float = 30.0):
    """Spawn the event stream in the background; returns the Popen handle."""
    argv = [REX, "events"]
    if session:
        argv += ["-s", session]
    argv += ["--json"]
    return subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
