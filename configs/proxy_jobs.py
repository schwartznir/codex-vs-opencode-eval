#!/usr/bin/env python3
"""Write the Harbor job configs for the Codex-vs-OpenCode comparison through the fairness proxy.

Reads configs/task_selection.json (configs/select_tasks.py) and writes configs/jobs/:
  pilot.yaml                     1 task per use case x {Codex, OpenCode} x {GLM-5.3, Kimi} x 1 attempt
  <model>-<family>.yaml          main run, one job per model and use case
  <model>-feature-<repo>.yaml    feature tasks split by Docker image (run one image at a time)

Codex runs as arm C (catalog + Codex's own base prompt, i.e. how Codex runs for real); the
no-catalog arm A is not run. Which provider serves each model is set in proxy/models.yaml.

  python3 configs/proxy_jobs.py [--proxy-host 172.17.0.1] [--port 4100] [--attempts 2] [--concurrent 2]
"""

import argparse
import json
import platform
import re
import subprocess
from collections import defaultdict
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
MODELS = {"glm": "glm-5.3", "kimi": "kimi-k3.1-pro"}
CODEX_VERSION = "0.174.0"          # latest on 2026-12-05; base prompt byte-identical to rust-v0.173.0 (checked)
OPENCODE = {"v2": ("opencode-v2", "2.4.5"), "v1": ("opencode", "1.19.6")}
LIMIT = {"context": 200000, "output": 32768}
JUDGE = "claude-opus-5-5"          # proxy model name of the repo_qa judge (proxy/models.yaml: judges)


def default_proxy_host() -> str:
    if platform.system() == "Darwin":
        return "host.docker.internal"
    out = subprocess.run(["ip", "-4", "addr", "show", "docker0"], capture_output=True, text=True).stdout
    m = re.search(r"inet (\d+\.\d+\.\d+\.\d+)", out)
    return m.group(1) if m else "172.17.0.1"


def allowed_hosts(host: str) -> list[str]:
    return [host, "192.168.65.0/24"] if host == "host.docker.internal" else [host]


def codex(model: str, url: str, host: str) -> dict:
    return {
        # import_path only: Harbor resolves a built-in `name` first and would silently ignore import_path
        # (every Codex run before 2026-12-05 17:38 ran the stock agent without catalog/prompt/apply_patch).
        "import_path": "agents.codex_zai:CodexProxyCatalogPrompt",
        "model_name": model,
        "skip_model_parsing": True,
        "model_api_key_name": "LITELLM_MASTER_KEY",   # agents only ever hold the proxy key
        "base_url": url,
        "extra_allowed_hosts": allowed_hosts(host),
        "kwargs": {"version": CODEX_VERSION, "config": "configs/codex.proxy.toml",
                   "reasoning_effort": "max", "disable_web_search": True},
    }


def opencode(model: str, url: str, host: str, edition: str) -> dict:
    name, version = OPENCODE[edition]
    models = {m: {"name": m, "limit": LIMIT} for m in MODELS.values()}
    if edition == "v2":
        native = {"providers": {"proxy": {
            "package": "@opencode/ai/providers/openai-compatible", "name": "fairness proxy",
            # Same patience as Codex (stream_idle_timeout_ms = 1 h): OpenCode 2.4.5 otherwise drops a request
            # after 5 min without response headers (default headerTimeout), losing its place in the NIM queue.
            "settings": {"baseURL": url, "apiKey": "{env:OPENAI_API_KEY}",
                         "headerTimeout": 3600000, "chunkTimeout": 3600000}, "models": models}},
            "autoupdate": False, "share": "disabled"}
    else:
        native = {"provider": {"proxy": {
            "npm": "@ai-sdk/openai-compatible", "name": "fairness proxy",
            "options": {"baseURL": url, "apiKey": "{env:OPENAI_API_KEY}"}, "models": models}},
            "lsp": False, "autoupdate": False, "share": "disabled"}
    return {
        "name": name,
        "model_name": f"proxy/{model}",
        "model_api_key_name": "LITELLM_MASTER_KEY",
        "extra_allowed_hosts": allowed_hosts(host),
        # No reasoning_effort here: Harbor would pass --variant max, which a custom proxy model
        # does not define ("Variant unavailable", pilot 2026-12-05). Effort is set by the proxy,
        # identically for both harnesses (proxy/fairness.py).
        "kwargs": {"version": version, "disable_web_search": True, "opencode_config": native},
    }


def job(name, datasets, agents, attempts, concurrent, url, args) -> dict:
    return {
        "job_name": name,
        "jobs_dir": "jobs",
        "n_attempts": attempts,
        "n_concurrent_trials": concurrent,
        "retry": {"max_retries": 2},
        # Same resources for every trial, sized for a 4-core / 15 GB host (tasks ask for 1-16 CPUs).
        "environment": {"type": "docker", "override_cpus": args.cpus, "override_memory_mb": args.memory_mb,
                        "suppress_override_warnings": True},
        # repo_qa grader: an OpenAI-style client pointed at the proxy's judge (same for both harnesses).
        # ${LITELLM_MASTER_KEY} is resolved by Harbor at run time and redacted from trial logs.
        "verifier": {"env": {"EVAL_API_KEY": "${LITELLM_MASTER_KEY}", "EVAL_BASE_URL": url, "EVAL_MODEL": JUDGE}},
        "datasets": datasets,
        "agents": agents,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--proxy-host", default=default_proxy_host())
    ap.add_argument("--port", type=int, default=4100)
    ap.add_argument("--opencode", choices=["v2", "v1"], default="v2")
    ap.add_argument("--attempts", type=int, default=2)
    ap.add_argument("--concurrent", type=int, default=2)
    ap.add_argument("--cpus", type=int, default=2)
    ap.add_argument("--memory-mb", type=int, default=6144)
    ap.add_argument("--models", nargs="+", default=["glm", "kimi"], choices=list(MODELS))
    ap.add_argument("--kimi-timeout-mult", type=float, default=3.0,
                    help="agent time-limit multiplier for Kimi jobs (slow free NIM endpoint); same for both harnesses")
    args = ap.parse_args()
    url, host = f"http://{args.proxy_host}:{args.port}/v1", args.proxy_host
    sel = json.loads((HERE / "task_selection.json").read_text())["families"]
    root = HERE.parent

    def ds(fam: str, names: list[str]) -> dict:
        return {"path": f"tasks/{sel[fam]['dataset']}", "task_names": names}

    def agents(m: str) -> list[dict]:
        return [codex(m, url, host), opencode(m, url, host, args.opencode)]

    files = {"pilot.yaml": job("pilot", [ds(f, v["pilot"]) for f, v in sel.items()],
                               [a for k in args.models for a in agents(MODELS[k])], 1, args.concurrent, url, args)}
    for key, m in MODELS.items():
        if key not in args.models:
            continue
        for fam, v in sel.items():
            if fam == "feature":     # one job per Docker image
                by_image = defaultdict(list)
                for t in v["main"]:
                    df = (root / "tasks" / v["dataset"] / t / "environment" / "Dockerfile").read_text()
                    repo = re.search(r"specs_([a-z_]+)-instance", df).group(1)
                    by_image[repo].append(t)
                for repo, names in sorted(by_image.items()):
                    files[f"{key}-feature-{repo}.yaml"] = job(f"{key}-feature-{repo}", [ds(fam, names)], agents(m),
                                                              args.attempts, args.concurrent, url, args)
            else:
                files[f"{key}-{fam}.yaml"] = job(f"{key}-{fam}", [ds(fam, v["main"])], agents(m),
                                                 args.attempts, args.concurrent, url, args)

    for f, cfg in files.items():
        if "repo_qa" in f:   # swe-atlas images: clear the /bin/bash entrypoint (see that file)
            cfg["environment"]["extra_docker_compose"] = [str(HERE / "compose-clear-entrypoint.yaml")]
        if "kimi" in f or (f == "pilot.yaml" and args.models == ["kimi"]):
            # Same x3 for every use case: at x1 the long-horizon pilot spent its whole hour waiting on the
            # congested free endpoint (129k tokens used, then AgentTimeoutError).
            cfg["agent_timeout_multiplier"] = args.kimi_timeout_mult
    # Second pilot (2026-12-05): the new hard use cases, both harnesses, Codex with its apply_patch tool.
    if "kimi" in args.models:
        new_fams = [f for f in ("multitask", "longhorizon") if f in sel]
        if new_fams:
            files["pilot2-kimi.yaml"] = job("pilot2-kimi", [ds(f, sel[f]["pilot"]) for f in new_fams],
                                            agents(MODELS["kimi"]), 1, args.concurrent, url, args)
            files["pilot2-kimi.yaml"]["agent_timeout_multiplier"] = 1.0
    out = HERE / "jobs"
    out.mkdir(exist_ok=True)
    header = ("# Generated by configs/proxy_jobs.py -- edit that script, not this file.\n"
              "# Proxy first (proxy/start.sh, PORT={port}); then from the repo root:\n"
              "#   PYTHONPATH=. harbor run -c configs/jobs/{f}\n")
    for f, cfg in files.items():
        (out / f).write_text(header.format(f=f, port=args.port) + yaml.safe_dump(cfg, sort_keys=False))
    print(f"wrote {len(files)} job files to {out} (proxy {url}, attempts {args.attempts}, concurrent {args.concurrent})")
    for f in files:
        print("  ", f)


if __name__ == "__main__":
    main()
