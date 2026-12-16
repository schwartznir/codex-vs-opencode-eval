#!/usr/bin/env python3
"""Summarise the requests captured by mock_endpoint.py: what each harness sends the model."""
import glob
import json
import sys


def text_of(content):
    if isinstance(content, str):
        return content
    return " ".join(c.get("text", "") for c in content or [])


for d in sys.argv[1:]:
    for f in sorted(glob.glob(f"{d}/*.json")):
        r = json.load(open(f))
        print(f"\n== {f}")
        if "input" in r:  # Responses API (Codex)
            msgs = [(m.get("role"), len(text_of(m.get("content")))) for m in r["input"] if m.get("type") == "message"]
            print("  protocol: responses | reasoning:", r.get("reasoning"), "| include:", r.get("include"))
            print("  messages (role, chars):", msgs, "| instructions chars:", len(r.get("instructions") or ""))
        else:  # Chat Completions (OpenCode)
            msgs = [(m["role"], len(text_of(m["content"]))) for m in r["messages"]]
            print("  protocol: chat | thinking:", r.get("thinking"), "| reasoning_effort:", r.get("reasoning_effort"),
                  "| max_tokens:", r.get("max_tokens"), "| temperature:", r.get("temperature"))
            print("  messages (role, chars):", msgs)
        names = [t.get("name") or t.get("function", {}).get("name") or t.get("type") for t in r.get("tools", [])]
        print(f"  tools ({len(names)}):", ", ".join(names))
