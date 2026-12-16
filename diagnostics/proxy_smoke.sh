#!/bin/bash
# End-to-end check on your machine before any Harbor run: Codex and OpenCode each do one
# tool-call round trip through the fairness proxy, per model, then the per-harness
# fidelity table is printed.
#   MODE=mock (default): upstream is diagnostics/mock_nim.py -- free, offline, no keys.
#   MODE=real: upstream is the deployment chosen in proxy/models.yaml -- needs its API key.
#   SMOKE_MODELS="glm-5.3"  to test one model only (default: both).
#   OPENCODE_BIN=/path/to/opencode  to force a binary; otherwise opencode2, then opencode.
#   The edition (1.x or 2.x) is read from --version and the matching config/CLI is used.
# Works on macOS (bash 3.2, BSD tools) and Linux.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(dirname "$HERE")"
. "$HERE/_portable.sh"
[ -x "$ROOT/.venv-proxy/bin/litellm" ] && export PATH="$ROOT/.venv-proxy/bin:$PATH"
require codex "npm i -g @openai/codex@0.174.0"
require litellm "python3 -m venv .venv-proxy && .venv-proxy/bin/pip install 'litellm[proxy]'"
require python3 "install Python 3"

# OpenCode: first of $OPENCODE_BIN, opencode2, ~/.opencode2/..., opencode; edition from --version.
OC_BIN=""
for c in "${OPENCODE_BIN:-}" "$(command -v opencode2 2>/dev/null || true)" \
         "$HOME/.opencode2/node_modules/.bin/opencode2" "$(command -v opencode 2>/dev/null || true)"; do
  [ -n "$c" ] && [ -x "$c" ] && { OC_BIN="$c"; break; }
done
[ -n "$OC_BIN" ] || require opencode "npm i -g @opencode/cli@2.4.5"
OC_VER=$("$OC_BIN" --version 2>/dev/null | head -1)
case "$OC_VER" in *v2.*|2.*) OC_EDITION=v2 ;; *) OC_EDITION=v1
  echo "note: $OC_BIN is OpenCode $OC_VER (1.x line); the experiment pins 2.4.5" >&2 ;; esac
MODELS="${SMOKE_MODELS:-glm-5.3 kimi-k3.1-pro}"

OUT="${OUT:-$PWD/proxy-smoke}"; rm -rf "$OUT"; mkdir -p "$OUT"/{upstream,codex_home,cwork,owork}
export NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost
export LITELLM_MASTER_KEY="${LITELLM_MASTER_KEY:-sk-$(openssl rand -hex 24)}" FAIRNESS_LOG="$OUT/proxy_calls.jsonl"
export ONLY_MODELS="$MODELS"
PIDS=(); trap 'kill ${PIDS[@]+"${PIDS[@]}"} 2>/dev/null' EXIT
if [ "${MODE:-mock}" = mock ]; then
  python3 "$HERE/mock_nim.py" 8780 "$OUT/upstream" & PIDS+=($!)
  export UPSTREAM_BASE=http://127.0.0.1:8780/v1
fi
HOST=127.0.0.1 PORT=4000 bash "$ROOT/proxy/start.sh" > "$OUT/proxy.log" 2>&1 & PIDS+=($!)
for _ in $(seq 60); do curl -s --noproxy '*' 127.0.0.1:4000/health/liveliness >/dev/null && break; sleep 2; done
curl -s --noproxy '*' 127.0.0.1:4000/health/liveliness >/dev/null || { echo "proxy did not start:"; tail -20 "$OUT/proxy.log"; exit 1; }
grep -E " -> " "$OUT/proxy.log" || true

{ printf 'model_catalog_json = "%s"\nmodel_instructions_file = "%s"\n' \
    "$ROOT/configs/proxy_models.json" "$ROOT/configs/codex_base_prompt_rust-v0.173.0.md"
  sed 's#^base_url = .*#base_url = "http://127.0.0.1:4000/v1"#' "$ROOT/configs/codex.proxy.toml"
} > "$OUT/codex_home/config.toml"
MJSON=$(for m in $MODELS; do printf '"%s":{"name":"%s","limit":{"context":200000,"output":32768}},' "$m" "$m"; done)
MJSON="{${MJSON%,}}"
if [ "$OC_EDITION" = v2 ]; then
  printf '{"providers":{"proxy":{"package":"@opencode/ai/providers/openai-compatible","name":"fairness proxy","settings":{"baseURL":"http://127.0.0.1:4000/v1","apiKey":"{env:OPENAI_API_KEY}"},"models":%s}},"autoupdate":false,"share":"disabled"}\n' "$MJSON" > "$OUT/owork/opencode.json"
else
  printf '{"provider":{"proxy":{"npm":"@ai-sdk/openai-compatible","name":"fairness proxy","options":{"baseURL":"http://127.0.0.1:4000/v1","apiKey":"{env:OPENAI_API_KEY}"},"models":%s}},"lsp":false,"autoupdate":false,"share":"disabled"}\n' "$MJSON" > "$OUT/owork/opencode.json"
fi

PROMPT="List the files in the current directory with a shell command, then say done."
for m in $MODELS; do
  (cd "$OUT/cwork" && OPENAI_API_KEY=$LITELLM_MASTER_KEY CODEX_HOME="$OUT/codex_home" run_limited 300 codex exec \
     --dangerously-bypass-approvals-and-sandbox --skip-git-repo-check --model "$m" --json \
     -c model_reasoning_effort=max -- "$PROMPT" </dev/null > "$OUT/codex.$m.jsonl" 2>&1 || true)
  if [ "$OC_EDITION" = v2 ]; then
    (cd "$OUT/owork" && OPENAI_API_KEY=$LITELLM_MASTER_KEY OPENCODE_FAKE_VCS=git run_limited 300 "$OC_BIN" run --standalone \
       --model="proxy/$m" --format=json --thinking --auto -- "$PROMPT" </dev/null > "$OUT/opencode.$m.jsonl" 2>&1 || true)
  else
    (cd "$OUT/owork" && OPENAI_API_KEY=$LITELLM_MASTER_KEY OPENCODE_FAKE_VCS=git run_limited 300 "$OC_BIN" --model="proxy/$m" \
       run --format=json --variant max --dangerously-skip-permissions -- "$PROMPT" </dev/null > "$OUT/opencode.$m.jsonl" 2>&1 || true)
  fi
done
echo "codex: $(codex --version 2>/dev/null) | opencode: $OC_VER ($OC_BIN)"
python3 "$ROOT/proxy/summarize_calls.py" "$FAIRNESS_LOG"
# Fail loudly if a harness never reached the proxy for a model (bad install, auth, config...).
FAIL=0
for m in $MODELS; do
  for h in codex opencode; do
    if ! python3 - "$FAIRNESS_LOG" "$h" "$m" "$ROOT/proxy/litellm.generated.yaml" <<'PY'
import json, sys
log, h, m, gen = sys.argv[1:]
want = "codex_exec" if h == "codex" else "opencode"
up = cur = None                       # upstream id served for proxy model m (from the generated config)
for line in open(gen):
    s = line.strip()
    if s.startswith("- model_name:"):
        cur = s.split(":", 1)[1].strip().strip("'\"")
    elif s.startswith("model:") and cur == m:
        up = s.split("/", 1)[1].strip().strip("'\"")
rows = [json.loads(l) for l in open(log) if l.strip()] if up else []
sys.exit(0 if any(r.get("harness") == want and r.get("model") == up for r in rows) else 1)
PY
    then
      echo "FAIL: $h made no calls for $m through the proxy. Last lines of its output:" >&2
      tail -5 "$OUT/$h.$m.jsonl" >&2; FAIL=1
    fi
  done
done
echo; echo "Expect for every harness/model: errors 0 (or only 429/503 that were retried), reasoning tokens>0,"
echo "follow-up calls carrying earlier reasoning n/n, identical 'settings seen' within a model. Logs: $OUT"
[ "$FAIL" = 0 ] || { echo "SMOKE TEST FAILED (see FAIL lines above)" >&2; exit 1; }
