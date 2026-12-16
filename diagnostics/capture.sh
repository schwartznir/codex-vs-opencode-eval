#!/bin/bash
# Show exactly what each pinned harness configuration sends the model, before spending
# tokens. Runs the three Codex arms and OpenCode against local mock endpoints that record
# every request. Needs codex and opencode on PATH. Usage: bash diagnostics/capture.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(dirname "$HERE")"
. "$HERE/_portable.sh"
require codex "npm i -g @openai/codex@0.173.0"
require opencode "npm i -g opencode-ai@1.19.6"
OUT="${OUT:-$PWD/harness-capture}"; rm -rf "$OUT"; mkdir -p "$OUT/work"
export NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost OPENAI_API_KEY=dummy
PIDS=(); trap 'kill ${PIDS[@]+"${PIDS[@]}"} 2>/dev/null' EXIT
PROMPT="Find where the tokenizer is implemented."

codex_arm() {  # name port extra-config-lines
  local name=$1 port=$2 extra=$3
  mkdir -p "$OUT/$name" "$OUT/$name.home"
  python3 "$HERE/mock_endpoint.py" "$port" "$OUT/$name" & PIDS+=($!); sleep 1
  { printf '%b' "$extra"; sed "s#https://api.z.ai/api/v1#http://127.0.0.1:$port/v1#" "$ROOT/configs/codex.glm.toml"; } \
    > "$OUT/$name.home/config.toml"
  (cd "$OUT/work" && CODEX_HOME="$OUT/$name.home" run_limited 120 codex exec --dangerously-bypass-approvals-and-sandbox \
     --skip-git-repo-check --model glm-5.3 --json --enable unified_exec -c model_reasoning_effort=max -- "$PROMPT" \
     </dev/null > "$OUT/$name.jsonl" 2>&1 || true)
}

codex_arm codex_A_fallback 8765 ""
codex_arm codex_B_zai_catalog 8766 "model_catalog_json = \"$ROOT/configs/zai_models.json\"\n"
codex_arm codex_C_catalog_prompt 8767 "model_catalog_json = \"$ROOT/configs/zai_models.json\"\nmodel_instructions_file = \"$ROOT/configs/codex_base_prompt_rust-v0.173.0.md\"\n"

mkdir -p "$OUT/opencode"; python3 "$HERE/mock_endpoint.py" 8768 "$OUT/opencode" & PIDS+=($!); sleep 1
cat > "$OUT/work/opencode.json" <<JSON
{"provider":{"zai":{"npm":"@ai-sdk/openai-compatible","name":"Z.ai",
  "options":{"baseURL":"http://127.0.0.1:8768/v1","apiKey":"{env:OPENAI_API_KEY}"},
  "models":{"glm-5.3":{"name":"GLM-5.3","limit":{"context":200000,"output":32768}}}}},
 "lsp":false,"autoupdate":false,"share":"disabled"}
JSON
(cd "$OUT/work" && OPENCODE_FAKE_VCS=git run_limited 120 opencode --model=zai/glm-5.3 run --format=json --variant max \
   --thinking --dangerously-skip-permissions -- "$PROMPT" </dev/null > "$OUT/opencode.jsonl" 2>&1 || true)

echo "codex $(codex --version 2>/dev/null) | opencode $(opencode --version 2>/dev/null)"
for f in "$OUT"/codex_*.jsonl; do
  echo "$(basename "$f" .jsonl): $(grep -h -o '"message":"Model metadata[^"]*"' "$f" || echo 'no metadata warning')"
done
python3 "$HERE/summarize.py" "$OUT"/codex_A_fallback "$OUT"/codex_B_zai_catalog "$OUT"/codex_C_catalog_prompt "$OUT/opencode"
