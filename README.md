# codex-vs-opencode-eval

Evaluation code for comparing two coding-agent harnesses, **Codex CLI** and **OpenCode**, with the model held
fixed. The model (Kimi K3.1 Pro) is served by **NVIDIA NIM**. Both harnesses run the same tasks in identical
Docker containers, and both reach the model through one fairness proxy. The only thing that changes between the
two arms is the harness.

```
 Harbor task container                 Fairness proxy (LiteLLM)            NVIDIA NIM
 ┌──────────────────────┐  requests   ┌──────────────────────────┐       ┌──────────────────────┐
 │ Codex CLI 0.174.0    │ ──────────► │ same reasoning effort    │ ────► │ moonshotai/          │
 │   or OpenCode 2.4.5  │             │ same 32k output budget   │       │   kimi-k3.1-pro      │
 └──────────────────────┘             │ rate limits absorbed     │       │ thinking on, max     │
            │ after the run            │ every call logged        │       └──────────────────────┘
            ▼                          └──────────────────────────┘
 grader: hidden tests, deterministic checks, or a blind LLM judge
```

## Methodology in brief

- **Model and endpoint.** Kimi K3.1 Pro (`moonshotai/kimi-k3.1-pro`) on NVIDIA NIM's OpenAI-compatible endpoint.
  Thinking is on at maximum effort for both harnesses, with a 32,768-token output budget and a 200k context window.
- **Fairness proxy** (`proxy/`). A LiteLLM proxy strips each harness's own reasoning and sampling settings and
  applies the same ones to both. It keeps at most 2 requests in flight to NIM and retries throttling up to 100 times,
  30 s apart, so neither harness ever sees a rate-limit error. It logs every call. Codex only speaks the Responses
  API, so the proxy bridges it to Chat Completions. Codex's `apply_patch` tool is verified to survive that bridge.
- **Harnesses** (`agents/`, `configs/`). Each harness runs in its best working configuration:
  - Codex CLI 0.174.0 with its own base prompt and a model-catalog entry (`configs/proxy_models.json`);
  - OpenCode 2.4.5 with its native OpenAI-compatible provider.

  Web search is off for both, and all actions are pre-approved.
- **Execution.** Harbor 0.27.0 runs every attempt in a fresh container with 2 CPUs and 6 GB of memory. Each task's
  time limit is multiplied by 3 for both harnesses, because the endpoint queues requests.
- **Tasks.** Public benchmarks (swe-rebench, swe-pair, swe-atlas-qna, long-horizon Terminal-Bench 2.0), drawn with
  a fixed seed (`configs/select_tasks.py`, `configs/task_selection*.json`). Also realistic scenarios built for this
  study, in `tasks/`:
  - `realwork-docs/grafana-restore-docs`: restore deleted Grafana documentation, with no git history and no
    internet.
  - `realwork-session/*`: multi-request sessions in one agent conversation (6, 14 and 26 requests). Rules are given
    once and checked on every later answer. The 26-request session pushes the context past compaction.
  - `realwork-wandb/*`: launch families of training experiments (nanoGPT, MNIST) with offline wandb tracking.

  Every grader we wrote was validated before use: a reference solution scores 1, and an empty or broken one
  scores 0.
- **Scoring rule** (fixed before the main run). Per task, solved beats not solved. If both solved, the one with more
  than 10% fewer tokens wins, then the one with less wall time. Infrastructure failures are excluded and counted.
- **Token accounting** (`analysis/report.py`):
  - OpenCode tokens are read from its own session database, across all sessions, because Harbor's count misses
    its background subagents.
  - In multi-request sessions, Codex counters are cumulative and OpenCode counters are per request.

## Layout

```
proxy/        models.yaml (model -> NIM deployment), render_config.py, fairness.py, start.sh
configs/      jobs/*.yaml (one Harbor job per use case), codex.*.toml, proxy_models.json (Codex catalog),
              select_tasks.py, patch_harbor.sh / patch_tasks.sh (benchmark fixes, identical for both harnesses)
agents/       codex_zai.py: Harbor Codex agent that installs the model catalog and base prompt
tasks/        realwork-*: the tasks built for this study, with graders and reference solutions
analysis/     report.py (tables), regrade_qna.py, real_time.py, status.py
diagnostics/  proxy_smoke.sh: one tool-call round trip per harness through the proxy (mock or real)
report/       make_figures.py: figures (Plotly)
run_jobs.sh   runs Harbor jobs one after another and cleans up task images
```

## Running

1. Export `NVIDIA_API_KEY` and `LITELLM_MASTER_KEY`. Keys are read from the environment and never stored in this
   repository.
2. Start the proxy: `PORT=4100 bash proxy/start.sh`.
3. Smoke test: `MODE=real bash diagnostics/proxy_smoke.sh`.
4. Run a job: `./run_jobs.sh kimi-bugfix` (configs in `configs/jobs/`). Job configs contain absolute paths to
   `configs/compose-clear-entrypoint.yaml`; adjust them to your checkout.
5. Tables: `python3 analysis/report.py jobs/kimi-*`.

Benchmark tasks other than `tasks/realwork-*` are not included. Fetch them with Harbor's dataset tooling, then
select them with `configs/select_tasks.py`. Send only public code and data to third-party model endpoints.
