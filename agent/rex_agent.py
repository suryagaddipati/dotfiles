#!/usr/bin/env python3
"""rex-agent — a lightweight, model-agnostic LLM agent on top of Rex.

Rex owns execution and orchestration; the LLM owns reasoning.
This file is the minimal reasoning loop that connects them.

Usage:
    rex-agent                      # interactive REPL
    rex-agent --task "..."         # one-shot
    rex-agent --resume             # resume previous conversation
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any

import llm
import local_tools
import state
import status
import tools

REX_ONLY_PROMPT = """You are an assistant running inside Rex, a terminal-oriented agent harness.
Rex owns execution, sessions and panes; you reason and plan.
You have ONLY the rex_* tools — Rex server tools and block tools. You cannot
read files or run shell commands. Rules:
- Do not invent tools or capabilities beyond what is provided.
- Terminal block methods act on the terminal the agent is attached to.
- When the user asks for something that needs execution, say what you can do
  with Rex and report honestly what you cannot do.
- Be concise in your final response.
"""

LOCAL_TOOLS_SUFFIX = """
You also have local_* tools for the local host:
- local_read: read a file (capped 12KB; credential-like paths refused).
- local_exec: run one allowlisted read-only command (rg/grep/find/git/ls/cat/...);
  use it to locate and inspect files — do not guess at paths.
"""



def build_ctx(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "session": args.session or "",
        "block_id": args.block_id or "",
        "allow_destructive": args.allow_destructive,
        "allow_exec": args.allow_exec,
        "local_tools": args.local_tools,
    }


def call_llm(messages: list[dict[str, Any]], tools_defs: list[dict[str, Any]], model: str | None,
             max_tokens: int | None = None):
    return llm.chat(messages, tools=tools_defs, timeout=120.0)


def main():
    p = argparse.ArgumentParser(description="Rex agent: LLM reasoning over the Rex harness")
    p.add_argument("--session", default="", help="Rex session label/ID to attach to (default: current session)")
    p.add_argument("--block-id", default="", help="Block ID to attach to (block tools)")
    p.add_argument("--model", default=None, help="Override REX_AGENT_MODEL")
    p.add_argument("--task", default="", help="One-shot task; non-interactive")
    p.add_argument("--resume", action="store_true", help="Resume the previous conversation")
    p.add_argument("--max-iterations", type=int, default=12)
    p.add_argument("--timeout", type=float, default=600.0, help="Wall-clock budget in seconds")
    p.add_argument("--allow-destructive", action="store_true",
                   help="Allow destructive Rex operations (write, block.close-like actions)")
    p.add_argument("--allow-exec", action="store_true",
                   help="Allow local_exec to run commands beyond the read-only allowlist (requires --local-tools)")
    p.add_argument("--local-tools", action="store_true",
                   help="Also expose local file/shell tools (local_read, local_exec) — NOT the default; default is Rex-only")
    p.add_argument("--system", default=None, help="System prompt (default: Rex-only; local variant appended with --local-tools)")
    args = p.parse_args()

    if args.allow_exec and not args.local_tools:
        print("--allow-exec has no effect without --local-tools (default is Rex-only)", file=sys.stderr)
    system = REX_ONLY_PROMPT if not args.local_tools else REX_ONLY_PROMPT + LOCAL_TOOLS_SUFFIX
    args.system = args.system or system

    registry = tools.ToolRegistry()
    ctx = build_ctx(args)
    tool_defs = registry.tool_definitions(ctx)
    if args.local_tools:
        tool_defs = tool_defs + local_tools.tool_definitions()

    messages: list[dict[str, Any]] = []
    if args.resume:
        messages = state.load(args.session or "default")
    messages = [{"role": "system", "content": args.system}] + messages

    if args.task:
        messages.append({"role": "user", "content": args.task})
        run_once(messages, registry, ctx, tool_defs, model=args.model,
                 max_iterations=args.max_iterations, timeout=args.timeout)
        state.save(args.session or "default", messages[1:])
        return 0

    # Interactive REPL
    status.idle("ready")
    while True:
        try:
            line = input("rex-agent> ").strip()
        except EOFError:
            print()
            break
        except KeyboardInterrupt:
            print("\ninterrupted")
            break
        if not line:
            continue
        if line in (":q", ":quit", "exit", "quit"):
            break
        if line == ":resume":
            messages[1:] = state.load(args.session or "default")
            print(f"(resumed {len(messages) - 1} messages)")
            continue
        if line == ":clear":
            messages = messages[:1]
            print("(conversation cleared)")
            continue
        messages.append({"role": "user", "content": line})
        try:
            run_once(messages, registry, ctx, tool_defs, model=args.model,
                     max_iterations=args.max_iterations, timeout=args.timeout)
        except Exception as e:
            print(f"agent error: {e}", file=sys.stderr)
        state.save(args.session or "default", messages[1:])
    return 0


def _fingerprint(name: str, args: dict[str, Any]) -> str:
    return json.dumps({"n": name, "a": args}, sort_keys=True)


def run_once(messages: list[dict[str, Any]], registry: tools.ToolRegistry, ctx: dict[str, Any],
             tool_defs: list[dict[str, Any]], model: str | None, max_iterations: int, timeout: float):
    start = time.monotonic()
    iteration = 0
    fails: dict[str, int] = {}
    while True:
        iteration += 1
        if iteration > max_iterations:
            print(f"(stopped after {max_iterations} iterations)", file=sys.stderr)
            break
        if time.monotonic() - start > timeout:
            print(f"(stopped after {timeout}s budget)", file=sys.stderr)
            break

        status.working(f"iter {iteration}", progress=min(95, iteration * 10))
        resp = call_llm(messages, tool_defs, model)
        message = (resp.get("choices") or [{}])[0].get("message") or {}
        msg_tool_calls = message.get("tool_calls")

        if not msg_tool_calls:
            content = message.get("content") or ""
            print(content)
            status.idle("ready")
            messages.append({"role": "assistant", "content": content})
            return

        messages.append({
            "role": "assistant",
            "content": message.get("content") or "",
            "tool_calls": msg_tool_calls,
        })
        for call in msg_tool_calls:
            name = call["function"]["name"]
            args = {}
            try:
                args = json.loads(call["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            print(f"→ {name}({json.dumps(args)[:200]})", file=sys.stderr)
            if name.startswith("local_") and ctx.get("local_tools"):
                result = local_tools.dispatch_local(name, args, ctx.get("allow_exec", False))
            elif name.startswith("local_"):
                result = {"ok": False, "error": "local tools are not enabled (use --local-tools)"}
            else:
                result = registry.dispatch(name, args, ctx)
            print(f"  ok={result.get('ok')}" + ("" if result.get("ok") else f": {result.get('error')}"), file=sys.stderr)
            messages.append({
                "role": "tool",
                "tool_call_id": call.get("id"),
                "content": json.dumps(result),
            })
            if result.get("ok"):
                fails.clear()
            else:
                fp = _fingerprint(name, args)
                fails[fp] = fails.get(fp, 0) + 1
                if fails[fp] >= 3:
                    note = (f"(stopped: repeated failing call {name}({json.dumps(args)[:120]}))")
                    print(note, file=sys.stderr)
                    messages.append({"role": "user", "content": note + ". Summarize what you found so far instead of retrying."})
                    return


if __name__ == "__main__":
    sys.exit(main())
