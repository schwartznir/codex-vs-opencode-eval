"""Supplementary (added 2026-12-07, not part of the pre-registered rule): success within a real-life
work budget. The user set the budget (75-90 min of real work) before this view was computed; we use 90.

Wall-clock minutes in this study mostly measure NVIDIA NIM's free-tier queue (even successful calls run
at ~4 output tokens/s), so each run's real-work time is rebuilt from:
  tool time   measured: Codex rollout function_call -> function_call_output timestamps;
              OpenCode tool parts time.ran -> time.completed
  model time  per model call: TTFT_S + output tokens (incl. reasoning) / SPEED, for each SPEED below
OpenCode background subagents can run in parallel: only its longest session is counted (a lower
bound on its real time, i.e. in OpenCode's favour). No Codex run used subagents.
usage: real_time.py JOB_DIR...  [BUDGET_MIN=90]"""
import importlib.util, json, os, sqlite3, statistics as st, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

BUDGET = float(os.environ.get("BUDGET_MIN", 90)); TTFT_S = 3.0; SPEEDS = (30, 60)
spec = importlib.util.spec_from_file_location("report", Path(__file__).with_name("report.py"))
rep = importlib.util.module_from_spec(spec); spec.loader.exec_module(rep)
ts = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def codex_parts(trial):
    tool = 0.0; outs = []
    for f in (trial / "agent" / "sessions").glob("*/*/*/*.jsonl"):
        calls = {}
        for l in open(f):
            r = json.loads(l); p = r.get("payload") or {}
            if p.get("type") in ("function_call", "custom_tool_call"):
                calls[p.get("call_id")] = ts(r["timestamp"])
            elif p.get("type") in ("function_call_output", "custom_tool_call_output") and p.get("call_id") in calls:
                tool += ts(r["timestamp"]) - calls.pop(p["call_id"])
            elif p.get("type") == "token_count":
                u = ((p.get("info") or {}).get("last_token_usage") or {})
                if u: outs.append(int(u.get("output_tokens") or 0))
    return [(tool, outs)]


def opencode_parts(trial):
    db = trial / "agent/opencode-v2/xdg-data/opencode/opencode.db"
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    per = defaultdict(lambda: [0.0, []])
    for sid, data in con.execute("select session_id, data from session_message where type='assistant'"):
        t = (json.loads(data) or {}).get("tokens") or {}
        per[sid][1].append(int(t.get("output") or 0) + int(t.get("reasoning") or 0))
    for sid, data in con.execute("select session_id, data from session_part where type='tool'"):
        tm = (json.loads(data) or {}).get("time") or {}
        if tm.get("ran") and tm.get("completed"):
            per[sid][0] += (tm["completed"] - tm["ran"]) / 1000
    return [tuple(v) for v in per.values()]


def real_minutes(row, speed):
    trial = Path(row["path"])
    parts = codex_parts(trial) if row["harness"] == "Codex" else opencode_parts(trial)
    return max((tool + sum(TTFT_S + o / speed for o in outs)) / 60 for tool, outs in parts) if parts else None


rows = [r for r in rep.load(sys.argv[1:]) if not r["infra"]]
print(f"Solved within {BUDGET:.0f} min of real work (tool time measured; model time at the given speed)\n")
print("| Use case | Speed (tok/s) | Tasks (paired) | Codex solved / within budget | OpenCode solved / within budget | Median real min (C / O) |")
print("|---|---|---|---|---|---|")
fams = defaultdict(list)
for r in rows: fams[r["family"]].append(r)
for fam, rs in sorted(fams.items()):
    for sp in SPEEDS:
        per = defaultdict(dict)
        for r in rs:
            per[r["task"]][r["harness"]] = (r["reward"] >= 1, real_minutes(r, sp))
        paired = {t: h for t, h in per.items() if "Codex" in h and "OpenCode" in h}
        if not paired: continue
        f = lambda h: (sum(v[h][0] for v in paired.values()),
                       sum(v[h][0] and v[h][1] is not None and v[h][1] <= BUDGET for v in paired.values()),
                       st.median(v[h][1] for v in paired.values() if v[h][1] is not None))
        c, o = f("Codex"), f("OpenCode")
        print(f"| {rep.FAMILY.get(fam, fam)} | {sp} | {len(paired)} | {c[0]} / **{c[1]}** | {o[0]} / **{o[1]}** | {c[2]:.0f} / {o[2]:.0f} |")
