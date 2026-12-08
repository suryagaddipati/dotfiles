"""Dynamic tool discovery and dispatch for the Rex agent.

Discovery: `rex api list --json` plus `rex api describe <method>` provide a
schema per server method. We prune to an allowlist, strip the wrapper-level
arguments (session_id / block_id are injected by the dispatcher), and emit
OpenAI-style function definitions. No hard-coded tool list.
"""
from __future__ import annotations

import json
from typing import Any

import rex_client

# Server API methods the agent may call.
SERVER_TOOLS = [
    "session.list",
    "session.view",
    "session.list_blocks",
    "session.create",
    "session.new_block",
    "session.new_split",
    "session.set_block_label",
    "session.focus_block",
    "session.set_label",
    "target.resolve",
    "server.status",
]

# Block methods the agent may call (com.superlogical.terminal.*).
BLOCK_METHODS = [
    "format",
    "pwd",
    "process",
    "list_dir",
    "program_status",
    "title",
    "size",
    "write",
    "resize",
]

DESTRUCTIVE = {"block.close", "session.destroy", "session.close_window", "session.close_layer"}

MAX_RESULT_BYTES = 12000


def _tool_name(method: str) -> str:
    return "rex_" + method.replace(".", "_")


def _block_tool_name(method: str) -> str:
    return "rex_block_" + method.replace(".", "_")


def cap_result(result: Any, max_bytes: int = MAX_RESULT_BYTES) -> Any:
    try:
        s = json.dumps(result, indent=1)
    except Exception:
        s = str(result)
    if len(s) > max_bytes:
        return s[:max_bytes] + f"\n...[truncated {len(s) - max_bytes} bytes]"
    return result


def _strip_keys(schema: dict[str, Any], drop: set[str]) -> dict[str, Any]:
    if not isinstance(schema, dict):
        return schema
    if schema.get("type") == "object" and isinstance(schema.get("properties"), dict):
        schema = dict(schema)
        schema["properties"] = {k: v for k, v in schema["properties"].items() if k not in drop}
        schema["required"] = [k for k in schema.get("required", []) if k not in drop]
        if not schema["properties"]:
            schema["properties"] = {}
    return schema


class ToolRegistry:
    def __init__(self):
        self.methods: dict[str, dict[str, Any]] = {}    # method -> schema
        self.blocks: dict[str, dict[str, Any]] = {}     # block method -> schema
        self._tool_map: dict[str, str] = {}            # tool name -> method
        self._load()

    def _load(self):
        try:
            listing = rex_client.list_methods()
        except rex_client.RexError as e:
            raise RuntimeError(f"could not discover Rex methods: {e}")

        items = listing.get("methods", []) if isinstance(listing, dict) else []
        by_name = {m["name"]: m for m in items if isinstance(m, dict) and m.get("name")}

        for name in SERVER_TOOLS:
            m = by_name.get(name)
            if not m:
                raise RuntimeError(f"server tool {name!r} is not provided by this Rex version")
            self.methods[name] = _strip_keys(m.get("input_schema") or {}, {"session_id", "block_id", "window_id", "created"})
            self._tool_map[_tool_name(name)] = name

        block_types = listing.get("block_types", []) if isinstance(listing, dict) else []
        blocks: dict[str, dict[str, Any]] = {}
        for bt in block_types:
            for m in bt.get("methods", []):
                name = m.get("name")
                if name in BLOCK_METHODS:
                    blocks[name] = m.get("args_schema") or {}
        self.blocks = blocks
        for name in BLOCK_METHODS:
            self._tool_map[_block_tool_name(name)] = "block:" + name

        missing = [n for n in BLOCK_METHODS if n not in self.blocks]
        if missing:
            raise RuntimeError(f"block tools not provided: {missing}")

    def tool_definitions(self, ctx: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        ctx = ctx or {}
        has_block = bool(ctx.get("block_id"))
        defs = []
        for method, schema in self.methods.items():
            # Tools that require a block to exist in the session: hide them
            # from the model entirely when we have no block context rather
            # than advertise a tool that can never succeed.
            if method == "session.focus_block" and not has_block:
                continue
            
            defs.append({
                "type": "function",
                "function": {
                    "name": _tool_name(method),
                    "description": f"Call Rex server method {method}.",
                    "parameters": schema,
                },
            })
        if not has_block:
            return defs  # block tools are all hidden without a block context
        for method, schema in self.blocks.items():
            defs.append({
                "type": "function",
                "function": {
                    "name": _block_tool_name(method),
                    "description": f"Call terminal block method {method}.",
                    "parameters": schema,
                },
            })
        return defs

    def dispatch(self, tool_name: str, args: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        try:
            return self._dispatch(tool_name, args, ctx)
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _dispatch(self, tool_name: str, args: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
        session = ctx.get("session")
        block_id = ctx.get("block_id")
        allow_destructive = ctx.get("allow_destructive", False)
        target = self._tool_map.get(tool_name)
        if target is None:
            return {"ok": False, "error": f"unknown tool {tool_name}"}

        if target.startswith("block:"):
            block_method = target[len("block:"):]
            if block_method in ("write",) and not allow_destructive:
                return {"ok": False, "error": "writing to a terminal requires --allow-destructive"}
            if not block_id:
                return {"ok": False, "error": "no block context (block_id missing)"}
            result = rex_client.block_method(block_method, args or {}, session, block_id)
            return {"ok": True, "method": block_method, "result": cap_result(result)}

        method = target
        if method in DESTRUCTIVE and not allow_destructive:
            return {"ok": False, "error": f"{method} is destructive; requires --allow-destructive"}
        call_args = dict(args or {})
        if method == "session.focus_block":
            if not block_id:
                return {"ok": False, "error": "no block context (block_id missing)"}
            call_args["block_id"] = block_id

        if method not in {"session.create", "session.new_block", "session.new_split", "server.status"}:
            if session and not str(session).startswith("session:"):
                pass  # the CLI resolves the label via -s; session_id is filled in by the CLI
            elif session:
                call_args["session_id"] = session
        result = rex_client.call(method, call_args, session=session)
        return {"ok": True, "method": method, "result": cap_result(result)}
