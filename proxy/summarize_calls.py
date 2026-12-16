#!/usr/bin/env python3
"""Per-harness, per-model fidelity table from the proxy log (proxy_calls.jsonl).

Check before trusting any result:
  - error rate and 429s are similar across harnesses (throttling must not pick a winner);
  - reasoning_tokens > 0 and reply reasoning present for BOTH harnesses;
  - on follow-up turns, earlier reasoning is carried back at a similar rate;
  - every call got the same chat_template_kwargs / max_tokens for a given model.
Token totals (all calls, incl. title/summary calls) are what free credits are spent on;
"per session" divides by first-turn agentic calls (~ trials, plus any subagents).
Usage: python3 summarize_calls.py proxy_calls.jsonl
"""
import json
import sys
from collections import Counter, defaultdict

rows = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1 else "proxy_calls.jsonl") if l.strip()]
groups = defaultdict(list)
for r in rows:
    groups[(r.get("harness"), r.get("model"))].append(r)

for (harness, model), rs in sorted(groups.items(), key=lambda x: (str(x[0][1]), str(x[0][0]))):
    ok = [r for r in rs if not r.get("error")]
    agentic = [r for r in ok if r.get("n_tools")]          # excludes title/summary calls
    follow = [r for r in agentic if r.get("n_assistant_turns")]
    status = Counter(str(r.get("status")) for r in rs if r.get("error"))
    tok = [r.get("reasoning_tokens") or 0 for r in agentic]
    print(f"\n== {harness} / {model}")
    print(f"  calls {len(rs)} | errors {len(rs) - len(ok)} {dict(status)} | agentic calls {len(agentic)}")
    if agentic:
        print(f"  reasoning: tokens>0 in {sum(t > 0 for t in tok) / len(tok):.0%} of calls, mean {sum(tok) / len(tok):.0f} tokens"
              f", mean reply reasoning {sum(r.get('reply_reasoning_chars') or 0 for r in agentic) / len(agentic):.0f} chars")
        print(f"  tool calls per call {sum(r.get('n_tool_calls') or 0 for r in agentic) / len(agentic):.2f}"
              f" | mean prompt tokens {sum(r.get('prompt_tokens') or 0 for r in agentic) / len(agentic):.0f}")
    if follow:
        carried = sum(1 for r in follow if r.get("assistant_turns_with_reasoning"))
        print(f"  follow-up calls carrying earlier reasoning: {carried}/{len(follow)}")
    p_tok = sum(r.get("prompt_tokens") or 0 for r in ok)
    c_tok = sum(r.get("completion_tokens") or 0 for r in ok)
    sessions = sum(1 for r in agentic if not r.get("n_assistant_turns"))
    per = f" | per session {(p_tok + c_tok) / sessions / 1e6:.2f}M over {sessions} sessions" if sessions else ""
    print(f"  tokens: prompt {p_tok / 1e6:.2f}M, completion {c_tok / 1e6:.2f}M{per}")
    print(f"  settings seen: " + str(Counter(json.dumps([r.get('settings'), r.get('max_tokens')]) for r in ok).most_common(3)))
