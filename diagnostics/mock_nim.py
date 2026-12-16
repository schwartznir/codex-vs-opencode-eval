#!/usr/bin/env python3
"""Mock of an upstream Chat Completions provider (NIM-like) for proxy tests.

Turn 1 (no tool result yet): returns reasoning_content + one shell tool call.
Turn 2+ (a tool result is present): returns reasoning_content + a final answer.
Every request body is saved to OUT_DIR so you can check what the provider receives:
tools, tool results, carried-over reasoning, chat_template_kwargs, max_tokens.

Usage: python3 mock_nim.py PORT OUT_DIR
"""

import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT, OUT = int(sys.argv[1]), sys.argv[2]
SHELL_TOOLS = ("exec_command", "bash", "shell", "shell_command")


def shell_args(tool: dict) -> dict:
    """Arguments for `ls` that fit the tool's own JSON schema (harnesses differ)."""
    props = (tool.get("function", {}).get("parameters") or {}).get("properties", {})
    key = next((k for k in ("cmd", "command") if k in props), "command")
    args = {key: ["ls"] if props.get(key, {}).get("type") == "array" else "ls"}
    if "description" in props:
        args["description"] = "List files"
    return args


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        body = json.dumps({"object": "list", "data": [{"id": "mock", "object": "model"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        req = json.loads(raw or b"{}")
        with open(f"{OUT}/{time.time():.3f}{self.path.replace('/', '_')}.json", "w") as f:
            json.dump(req, f, indent=1)
        msgs = req.get("messages", [])
        tools = [t.get("function", {}).get("name") for t in req.get("tools", [])]
        has_tool_result = any(m.get("role") == "tool" for m in msgs)
        shell_tool = next((t for t in req.get("tools", []) if t.get("function", {}).get("name") in SHELL_TOOLS), None)
        shell = shell_tool["function"]["name"] if shell_tool else None
        if not has_tool_result and shell and len(tools) > 2:   # skip title/summary calls
            delta = {"role": "assistant", "reasoning_content": "I should list the files first.",
                     "tool_calls": [{"index": 0, "id": "call_1", "type": "function",
                                     "function": {"name": shell, "arguments": json.dumps(shell_args(shell_tool))}}]}
            finish = "tool_calls"
        else:
            delta = {"role": "assistant", "reasoning_content": "The listing answers it.", "content": "Done: listed files."}
            finish = "stop"
        usage = {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120,
                 "completion_tokens_details": {"reasoning_tokens": 8}}
        base = {"id": "c1", "created": int(time.time()), "model": req.get("model", "mock")}
        if req.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            chunks = [{**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                      {**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": finish}], "usage": usage}]
            for c in chunks:
                self.wfile.write(f"data: {json.dumps(c)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")
        else:
            msg = {k: v for k, v in delta.items()}
            if "tool_calls" in msg:
                msg["tool_calls"] = [{k: v for k, v in tc.items() if k != "index"} for tc in msg["tool_calls"]]
            out = {**base, "object": "chat.completion", "choices": [{"index": 0, "message": msg, "finish_reason": finish}], "usage": usage}
            body = json.dumps(out).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)


ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
