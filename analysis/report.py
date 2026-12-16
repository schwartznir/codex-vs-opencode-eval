#!/usr/bin/env python3
"""Codex vs OpenCode results table (Markdown) from Harbor job directories.

  python3 analysis/report.py jobs/glm-bugfix jobs/kimi-paper ...   # or: jobs/*  (skips _aborted)

Per use case x model: success rate per harness, paired difference (Codex - OpenCode) over tasks
with a bootstrap 95% CI, task-level wins/losses/ties, tokens and minutes per trial.
A trial counts for a harness if the agent ran: agent crashes and timeouts score 0 (they are the
harness's failure). Infrastructure failures (environment build, agent install, verifier errors)
are excluded from scoring and listed separately; if they differ between harnesses, say so.
"""
import json
import random
import statistics as st
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

FAMILY = {"realwork-session": "Multi-turn working session (6 requests, rules given once; built for this study)", "realwork-docs": "Restore deleted docs in a huge repo, no git history or internet (built for this study)", "realwork-wandb": "Launch 2 experiment families in wandb (built for this study)", "swe-atlas-qna-vague": "Vague questions on huge repos (swe-atlas rubrics; Sonnet 5.5 judge)", "swe-atlas-qna-huge": "Huge-repo Q&A (swe-atlas: Grafana, WP Calypso; Sonnet 5.5 judge)", "swe-rebench-07-2026": "Fix a bug (swe-rebench)", "featurebench-lite": "Add a feature (featurebench)",
          "swe-atlas-qna": "Understand a repo, Q&A (swe-atlas)", "researchcodebench": "Paper to code (researchcodebench)",
          "swe-pair": "Two bugs, one report (swe-pair)", "long-horizon-terminal-bench-2.0": "Long session (LH-TB2)"}
HARNESS = {"codex": "Codex", "codex-proxy-catalog-prompt": "Codex", "opencode-v2": "OpenCode"}
# Exceptions that say nothing about the harness: the trial never got a fair run or fair grade.
PROVIDER_DOWN = ("exceeded retry limit", "stream disconnected before completion", "ServiceUnavailableError",
                 "queue max_wait_ms limit reached", "provider.rate-limit", "provider.transport", "ETIMEDOUT")
INFRA = ("EnvironmentStartTimeoutError", "EnvironmentBuildError", "AgentSetupTimeoutError", "AgentInstallError",
         "VerifierTimeoutError", "VerifierError", "RewardFileNotFoundError", "DockerError", "CancelledError")


def load(dirs):
    rows = []
    for d in dirs:
        for f in Path(d).glob("*/result.json"):
            if "_aborted" in f.parts:
                continue
            r = json.loads(f.read_text())
            a = r.get("agent_info") or {}
            ex = (r.get("exception_info") or {}).get("exception_type") or ""
            msg = (r.get("exception_info") or {}).get("exception_message") or ""
            # Agent install failures surface as NonZeroAgentExitCodeError raised during setup.
            if ex == "NonZeroAgentExitCodeError" and (r.get("agent_execution") or {}).get("started_at") is None:
                ex = "AgentInstallError"
            rew = ((r.get("verifier_result") or {}).get("rewards") or {}).get("reward")
            rt = f.parent / "verifier" / "reward.txt"
            if rew is None and ex == "VerifierOutputParseError" and rt.exists():
                # realwork-wandb graders first wrote a check list into reward.json, which Harbor rejects as
                # non-numeric; the grade itself is in reward.txt (fixed in the grader 2026-12-07)
                rew, ex = float(rt.read_text().strip()), ""
            rg = f.parent / "verifier" / "regraded.json"   # repo Q&A: rubrics the judge refused, re-graded
            if rg.exists():                                  # (analysis/regrade_qna.py)
                rew = json.loads(rg.read_text())["reward"]
            ar = r.get("agent_result") or {}
            ae = r.get("agent_execution") or {}
            mins = None
            if ae.get("started_at") and ae.get("finished_at"):
                mins = (datetime.fromisoformat(ae["finished_at"].replace("Z", "+00:00")) -
                        datetime.fromisoformat(ae["started_at"].replace("Z", "+00:00"))).total_seconds() / 60
            steps = words = None
            tj = f.parent / "agent" / "trajectory.json"
            if tj.exists():
                try:
                    t = json.loads(tj.read_text())
                    ag = [x for x in t.get("steps", []) if x.get("source") == "agent"]
                    steps = len(ag)
                    words = sum(len(x["message"].split()) for x in ag if isinstance(x.get("message"), str))
                except Exception:
                    pass
            agent_dirs = [f.parent / "agent"]
            sr = r.get("step_results") or []
            if sr:
                # Multi-step session trial (realwork-session): Harbor leaves the top-level agent result empty and
                # keeps one per step. Minutes = sum of the steps' agent time. Codex resumes its rollout file, so
                # each step's trajectory and token totals are cumulative and the last step holds the whole
                # session (checked: step 2 trajectory contains step 1's messages; agent_result == trajectory
                # final_metrics on single-step Codex trials). OpenCode's per-step trajectory holds that step only
                # (summed here); its session database is cumulative (read from the last step below).
                durs = []
                for x in sr:
                    xe = x.get("agent_execution") or {}
                    if xe.get("started_at") and xe.get("finished_at"):
                        durs.append((datetime.fromisoformat(xe["finished_at"].replace("Z", "+00:00")) -
                                     datetime.fromisoformat(xe["started_at"].replace("Z", "+00:00"))).total_seconds() / 60)
                mins = sum(durs) if durs else None
                if any((x.get("agent_execution") or {}).get("started_at") for x in sr):
                    ae = dict(ae, started_at=True)
                agent_dirs = [d for d in (f.parent / "steps" / x["step_name"] / "agent" for x in sr) if d.exists()]
                trajs = []
                for d in agent_dirs:
                    try:
                        trajs.append(json.loads((d / "trajectory.json").read_text()))
                    except Exception:
                        pass
                def _sw(t):
                    ag = [x for x in t.get("steps", []) if x.get("source") == "agent"]
                    return len(ag), sum(len(x["message"].split()) for x in ag if isinstance(x.get("message"), str))
                if trajs and "codex" in (a.get("name") or ""):
                    fm = trajs[-1].get("final_metrics") or {}
                    ar = dict(ar, n_input_tokens=fm.get("total_prompt_tokens"), n_cache_tokens=fm.get("total_cached_tokens"),
                              n_output_tokens=fm.get("total_completion_tokens"))
                    steps, words = _sw(trajs[-1])
                elif trajs:
                    steps, words = (sum(v) for v in zip(*(_sw(t) for t in trajs)))
            # The run died because the model provider stayed unavailable after all retries (NIM free-tier
            # congestion): the provider's failure, not the harness's. Checked on the agent's own log tail.
            provider_down = False
            if ex:
                tail = msg
                for lf in (x for d in agent_dirs for x in d.glob("*.txt")):
                    try:
                        tail += lf.read_text(errors="replace")[-3000:]
                    except OSError:
                        pass
                provider_down = any(k in tail for k in PROVIDER_DOWN)
            partial = None                       # supplementary: graders that report partial credit
            rj = f.parent / "verifier" / "reward.json"
            if rj.exists():
                try:
                    partial = json.loads(rj.read_text()).get("partial")
                except Exception:
                    pass
            elif sr:                             # multi-step: mean of the steps' partial credit
                partial = ((r.get("verifier_result") or {}).get("rewards") or {}).get("partial")
            if rg.exists():                      # repo Q&A: share of rubrics met
                partial = json.loads(rg.read_text()).get("agg_score")
            # OpenCode: Harbor reads tokens from the main session's stdout only, missing background
            # subagents (one run: main 1.10M, subagent 3.18M input). Use OpenCode's own session database,
            # all sessions: input = input + cache read, output = output + reasoning (Codex's output_tokens
            # already include reasoning; Harbor folds Codex subagents in).
            oc_db = agent_dirs[-1] / "opencode-v2" / "xdg-data" / "opencode" / "opencode.db" if agent_dirs else f.parent / "_none"
            oc_db = oc_db if oc_db.exists() else None   # fixed path: agent dir can hold huge repo snapshots
            if oc_db is not None:
                try:
                    import sqlite3
                    con = sqlite3.connect(f"file:{oc_db}?mode=ro", uri=True)
                    ti = to = msgs = 0
                    for (data,) in con.execute("select data from session_message"):
                        try:
                            t = (json.loads(data) or {}).get("tokens")
                        except Exception:
                            continue
                        if isinstance(t, dict):
                            msgs += 1
                            ti += int(t.get("input") or 0) + int((t.get("cache") or {}).get("read") or 0)
                            to += int(t.get("output") or 0) + int(t.get("reasoning") or 0)
                    n_sub = con.execute("select count(*) from session_v2 where parent_id is not null").fetchone()[0]
                    con.close()
                    if msgs:
                        ar = dict(ar, n_input_tokens=ti, n_output_tokens=to)
                        steps = msgs
                except Exception:
                    pass
            rows.append({
                "path": str(f.parent),
                "family": r.get("source") or Path(r["task_id"]["path"]).parent.name,
                "task": r["task_name"].split("/")[-1], "harness": HARNESS.get(a.get("name"), a.get("name")),
                "model": (a.get("model_info") or {}).get("name", "").replace("proxy/", ""),
                "version": a.get("version"), "exception": ex, "msg": msg[-160:],
                # The agent never started (container/env/install failure) -> says nothing about the harness.
                "infra": any(x in ex for x in INFRA) or bool(ex and not ae.get("started_at")) or provider_down,
                "reward": float(rew) if rew is not None else 0.0,
                "in_tok": ar.get("n_input_tokens") or 0, "cached": ar.get("n_cache_tokens") or 0,
                "out_tok": ar.get("n_output_tokens") or 0, "mins": mins, "steps": steps, "words": words, "partial": partial,
            })
    return rows


def boot_ci(diffs, n=10000, seed=0):
    if len(diffs) < 2:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    means = sorted(st.mean(rng.choice(diffs) for _ in diffs) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


def main():
    dirs = sys.argv[1:] or [str(p) for p in Path("jobs").iterdir() if p.is_dir() and p.name != "_aborted"]
    rows = load(dirs)
    scored = [r for r in rows if not r["infra"]]
    out = ["| Use case | Model | Tasks (paired) | Codex success | OpenCode success | Codex − OpenCode (95% CI) | Task W/L/T | Tokens in/out per trial (C / O) | Min per trial (C / O) |",
           "|---|---|---|---|---|---|---|---|---|"]
    groups = defaultdict(list)
    for r in scored:
        groups[(r["family"], r["model"])].append(r)
    for (fam, model), rs in sorted(groups.items()):
        per = defaultdict(lambda: defaultdict(list))
        for r in rs:
            per[r["task"]][r["harness"]].append(r["reward"])
        paired = {t: h for t, h in per.items() if "Codex" in h and "OpenCode" in h}
        if not paired:
            continue
        c = [st.mean(h["Codex"]) for h in paired.values()]
        o = [st.mean(h["OpenCode"]) for h in paired.values()]
        d = [a - b for a, b in zip(c, o)]
        lo, hi = boot_ci(d)
        w = sum(x > 0 for x in d); l = sum(x < 0 for x in d); t = len(d) - w - l

        def tok(h):
            x = [r for r in rs if r["harness"] == h]
            return f"{st.mean(r['in_tok'] for r in x)/1e6:.2f}M/{st.mean(r['out_tok'] for r in x)/1e3:.0f}k" if x else "–"

        def mins(h):
            x = [r["mins"] for r in rs if r["harness"] == h and r["mins"] is not None]
            return f"{st.mean(x):.0f}" if x else "–"
        out.append(f"| {FAMILY.get(fam, fam)} | {model} | {len(paired)} | {st.mean(c):.0%} | {st.mean(o):.0%} | "
                   f"{st.mean(d):+.0%} ({lo:+.0%} to {hi:+.0%}) | {w}/{l}/{t} | {tok('Codex')} / {tok('OpenCode')} | "
                   f"{mins('Codex')} / {mins('OpenCode')} |")
    print("\n".join(out))
    # Pre-registered per-task rule (fixed 2026-12-05, before any main-run result):
    #  1. solved vs not solved decides; 2. both solved -> fewer total tokens wins (within 10% = tie,
    #     then less wall time wins); 3. both failed -> tie on outcome (efficiency still reported).
    print("\n**Per-task verdict (success first; if both solved: fewer tokens, then less time)**\n")
    print("| Use case | Model | Codex wins | OpenCode wins | Ties | both solved: Codex cheaper / OpenCode cheaper |")
    print("|---|---|---|---|---|---|")
    for (fam, model), rs in sorted(groups.items()):
        per = defaultdict(lambda: defaultdict(list))
        for r in rs:
            per[r["task"]][r["harness"]].append(r)
        cw = ow = ti = cc = oc = 0
        for t, h in per.items():
            if "Codex" not in h or "OpenCode" not in h:
                continue
            c, o = h["Codex"], h["OpenCode"]
            sc, so = st.mean(x["reward"] for x in c), st.mean(x["reward"] for x in o)
            if sc > so:
                cw += 1; continue
            if so > sc:
                ow += 1; continue
            if sc == 0:
                ti += 1; continue
            tc = st.mean(x["in_tok"] + x["out_tok"] for x in c)
            to = st.mean(x["in_tok"] + x["out_tok"] for x in o)
            if abs(tc - to) > 0.10 * max(tc, to):
                if tc < to:
                    cw += 1; cc += 1
                else:
                    ow += 1; oc += 1
            else:
                mc = st.mean(x["mins"] or 0 for x in c); mo = st.mean(x["mins"] or 0 for x in o)
                if mc < mo:
                    cw += 1; cc += 1
                elif mo < mc:
                    ow += 1; oc += 1
                else:
                    ti += 1
        print(f"| {FAMILY.get(fam, fam)} | {model} | {cw} | {ow} | {ti} | {cc} / {oc} |")
    print("\n**Efficiency (all scored trials)**\n")
    print("| Use case | Model | Harness | Trials | Solved | Partial credit (if graded) | Input tok | Output tok | Agent steps | Words written | Minutes | Tokens per solved task |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for (fam, model), rs in sorted(groups.items()):
        for h in ("Codex", "OpenCode"):
            x = [r for r in rs if r["harness"] == h]
            if not x:
                continue
            solved = sum(r["reward"] >= 1 for r in x)
            def m(k):
                v = [r[k] for r in x if r[k] is not None]
                return st.mean(v) if v else float("nan")
            tps = sum(r["in_tok"] + r["out_tok"] for r in x) / solved if solved else float("nan")
            pc = [r["partial"] for r in x if r["partial"] is not None]
            pcs = f"{st.mean(pc):.0%}" if pc else "–"
            print(f"| {FAMILY.get(fam, fam)} | {model} | {h} | {len(x)} | {solved} | {pcs} | {m('in_tok')/1e6:.2f}M | {m('out_tok')/1e3:.1f}k | "
                  f"{m('steps'):.0f} | {m('words'):.0f} | {m('mins'):.1f} | {tps/1e6:.2f}M |")
    # Failure accounting, so infrastructure problems are visible and checked for symmetry.
    print("\n| Model | Harness | Trials | Scored | Agent crash/timeout (scored 0) | Infra failures (excluded) |\n|---|---|---|---|---|---|")
    acc = defaultdict(lambda: [0, 0, 0, 0])
    for r in rows:
        k = (r["model"], r["harness"]); acc[k][0] += 1
        if r["infra"]:
            acc[k][3] += 1
        else:
            acc[k][1] += 1
            if r["exception"]:
                acc[k][2] += 1
    for (m, h), (n, s, cr, inf) in sorted(acc.items()):
        print(f"| {m} | {h} | {n} | {s} | {cr} | {inf} |")
    vers = sorted({(r["harness"], r["version"]) for r in rows})
    print("\nHarness versions seen: " + ", ".join(f"{h} {v}" for h, v in vers))


if __name__ == "__main__":
    main()
