#!/usr/bin/env python3
"""Progress of the queued Harbor jobs: done / running / queued per job, ETA, points per harness.
  python3 analysis/status.py
"""
import json
import re
import statistics as st
import time
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ["pilot2-kimi", "pilot2-kimi-opencode-swepair", "kimi-bugfix", "kimi-paper", "kimi-repo_qa", "kimi-multitask", "kimi-wandb", "kimi-hugeqa", "kimi-real", "kimi-real-b", "kimi-real-c", "kimi-real-d", "kimi-marathon", "kimi-marathon-xl", "kimi-vagueqa", "kimi-feature-mlflow", "kimi-feature-pandas", "kimi-feature-seaborn", "kimi-longhorizon", "kimi-repo_qa-rerun-codex", "kimi-repo_qa-rerun-opencode", "glm-real", "glm-marathon-xl", "glm-hugeqa", "kimi-foldseek-confirm", "kimi-langchain", "small-paper-glmflash", "small-paper-nemotron"]
CONCURRENT = 2
HARNESS = {"codex": "Codex", "codex-proxy-catalog-prompt": "Codex", "opencode-v2": "OpenCode"}


PROVIDER_DOWN = ("exceeded retry limit", "stream disconnected before completion", "ServiceUnavailableError",
                 "queue max_wait_ms limit reached", "provider.rate-limit", "provider.transport", "ETIMEDOUT")
INFRA = ("EnvironmentStartTimeoutError", "EnvironmentBuildError", "AgentSetupTimeoutError", "AgentInstallError",
         "VerifierTimeoutError", "VerifierError", "RewardFileNotFoundError", "DockerError", "CancelledError")
USE_CASE = {"bugfix": "Fix a bug", "paper": "Paper to code (1 model reply; not a harness test)",
            "repo_qa": "Understand a repo (Q&A)", "hugeqa": "Huge-repo Q&A (Grafana, Calypso)", "wandb": "Launch 2 experiment families (wandb)", "vagueqa": "Vague questions, huge repos", "multitask": "Two bugs at once", "feature": "Add a feature",
            "longhorizon": "Long session", "real": "Real-life: 3 multi-turn sessions + restore deleted docs (score = share of requests passed)"}


def bar(done, run, total, width=24):
    d = round(width * done / total) if total else 0
    r = round(width * run / total) if total else 0
    return "[" + "#" * d + ">" * r + "." * max(0, width - d - r) + "]"


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def main():
    now = time.time()
    rows, durs, pts = [], [], {}
    for name in QUEUE:
        cf = ROOT / "configs" / "jobs" / f"{name}.yaml"
        cf = cf if cf.exists() else ROOT / "configs" / "jobs" / "held" / f"{name}.yaml"
        cfg = yaml.safe_load(cf.read_text())
        total = sum(len(d.get("task_names") or []) for d in cfg["datasets"]) * len(cfg["agents"]) * cfg["n_attempts"]
        jd = ROOT / "jobs" / cfg["job_name"]
        done = run = 0
        for t in (jd.iterdir() if jd.exists() else []):
            if not (t / "config.json").exists():
                continue
            rf = t / "result.json"
            if not rf.exists():
                run += 1
                continue
            done += 1
            r = json.loads(rf.read_text())
            a = HARNESS.get((r.get("agent_info") or {}).get("name"), "?")
            ae = r.get("agent_execution") or {}
            if r.get("started_at") and r.get("finished_at") and ae.get("started_at") and "paper" not in name:
                durs.append((ts(r["finished_at"]) - ts(r["started_at"])) / 60)
            if name.startswith("pilot"):
                continue
            fam = USE_CASE.get(name.split("-")[1], name)
            p = pts.setdefault((fam, a), {"points": 0.0, "scored": 0, "infra": 0})
            ex = (r.get("exception_info") or {}).get("exception_type")
            if ex == "VerifierOutputParseError" and (t / "verifier" / "reward.txt").exists():
                ex = None                        # grade is in reward.txt (see analysis/report.py)
            if ex:                                   # same infrastructure rule as analysis/report.py
                tail = (r.get("exception_info") or {}).get("exception_message") or ""
                for lf in (t / "agent").glob("*.txt"):
                    try:
                        tail += lf.read_text(errors="replace")[-3000:]
                    except OSError:
                        pass
                if (not ae.get("started_at") or any(x in ex for x in INFRA)
                        or any(k in tail for k in PROVIDER_DOWN)):
                    p["infra"] += 1
                    continue
            p["scored"] += 1
            rew = ((r.get("verifier_result") or {}).get("rewards") or {}).get("reward")
            if rew is None and (t / "verifier" / "reward.txt").exists():
                rew = float((t / "verifier" / "reward.txt").read_text().strip() or 0)
            rew = rew or 0
            rg = t / "verifier" / "regraded.json"          # repo Q&A re-grades (analysis/regrade_qna.py)
            if rg.exists():
                rew = json.loads(rg.read_text())["reward"]
            p["points"] += float(rew)
        rows.append((name, done, run, total))

    log = (ROOT / "logs" / "run_jobs.log").read_text().splitlines()
    starts = [l for l in log if " start " in l]
    print(f"status {datetime.now():%Y-%m-%d %H:%M}  (last job event: {starts[-1][4:23] if starts else '-'})\n")
    tot_d = tot_r = tot_t = 0
    for name, d, r, t in rows:
        tot_d += d; tot_r += r; tot_t += t
        state = "done" if d >= t else ("running" if r or d else "queued")
        print(f"  {name:24s} {bar(d, r, t)} {d:>2}/{t:<2} done  {r} running  {state}")
    main_rows = [x for x in rows if not x[0].startswith("pilot")]
    md = sum(x[1] for x in main_rows); mt = sum(x[3] for x in main_rows)
    print(f"\n  MAIN RUN                 {bar(md, sum(x[2] for x in main_rows), mt)} {md}/{mt} runs")
    remaining = tot_t - tot_d
    if durs:
        avg = st.mean(durs)
        eta_h = remaining * avg / CONCURRENT / 60
        print(f"  avg {avg:.0f} min per run (wall clock, {len(durs)} runs where the agent worked; rough until main-run data)  ->  ETA all queued work ~{eta_h:.0f} h "
              f"(~{eta_h/24:.1f} days), {CONCURRENT} at a time")
    print("\n  Solved / scored, per use case (main run; includes unpaired runs; tokens and paired")
    print("  comparisons: analysis/report.py or REPORT.md)")
    print("  (runs lost to infrastructure, e.g. model provider down or agent install failed, are excluded)")
    print(f"  {'use case':52s} {'Codex':>9s} {'OpenCode':>9s}")
    for fam in dict.fromkeys(USE_CASE.values()):
        c, o = pts.get((fam, "Codex")), pts.get((fam, "OpenCode"))
        if not (c or o):
            continue
        f = lambda p: f"{p['points']:.0f}/{p['scored']}" if p else "-"
        print(f"  {fam:52s} {f(c):>9s} {f(o):>9s}")


if __name__ == "__main__":
    main()
