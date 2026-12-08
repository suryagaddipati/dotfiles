#!/usr/bin/env python3
"""Local mock LLM endpoint for rex-agent end-to-end testing. No secrets required."""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        try:
            req = json.loads(body)
        except Exception:
            self._send(400, {"error": "bad json"})
            return

        messages = req.get("messages", [])
        tool_results = [m for m in messages if m.get("role") == "tool"]

        if not tool_results:
            # First pass: call rex_block_format (read screen) as a tool.
            msg = {
                "role": "assistant",
                "content": "",
                "tool_calls": [{
                    "id": "call_mock_1",
                    "type": "function",
                    "function": {
                        "name": "rex_block_format",
                        "arguments": json.dumps({"format": "text"}),
                    },
                }],
            }
        else:
            msg = {"role": "assistant", "content": "The terminal screen was inspected and the task is complete."}

        self._send(200, {
            "id": "chatcmpl-mock",
            "object": "chat.completion",
            "created": 0,
            "model": req.get("model", "mock"),
            "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if not tool_results else "stop"}],
        })

    def _send(self, code: int, obj: dict):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    print(port, flush=True)
    server.serve_forever()
