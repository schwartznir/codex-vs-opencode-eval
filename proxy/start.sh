#!/bin/bash
# Start the fairness proxy on :4000. Needs LITELLM_MASTER_KEY plus the API key of each
# deployment selected in models.yaml (printed on start). UPSTREAM_BASE redirects every
# deployment to one URL, e.g. diagnostics/mock_nim.py for the mock smoke test.
set -euo pipefail
cd "$(dirname "$0")"
# Prefer LiteLLM from ../.venv-proxy (kept apart from Harbor's dependencies).
[ -x ../.venv-proxy/bin/litellm ] && export PATH="$PWD/../.venv-proxy/bin:$PATH"
: "${LITELLM_MASTER_KEY:?set LITELLM_MASTER_KEY (sk-...)}"
command -v litellm >/dev/null || { echo "litellm not found: python3 -m venv .venv-proxy && .venv-proxy/bin/pip install 'litellm[proxy]'" >&2; exit 1; }
# render_config.py needs PyYAML. LiteLLM depends on it, so prefer LiteLLM's own interpreter
# (read from the litellm script's shebang) over whatever python3 is first on PATH.
pick_python() {
  local lb sb c
  lb=$(command -v litellm)
  sb=$(head -1 "$lb" | sed -n 's/^#![[:space:]]*//p')
  [ "$sb" = /bin/sh ] && sb=$(sed -n '2s/^[^"]*"\([^"]*\)".*/\1/p' "$lb")   # pip's long-path form
  for c in "$PWD/../.venv-proxy/bin/python" "$sb" python3 python; do
    [ -n "$c" ] || continue
    "$c" -c 'import yaml' >/dev/null 2>&1 && { echo "$c"; return 0; }
    $c -c 'import yaml' >/dev/null 2>&1 && { echo "$c"; return 0; }      # e.g. "/usr/bin/env python3"
  done
  return 1
}
PY=$(pick_python) || { echo "no Python with PyYAML found; reinstall the proxy venv: python3 -m venv .venv-proxy && .venv-proxy/bin/pip install 'litellm[proxy]'" >&2; exit 1; }
KEYS=$($PY render_config.py)                # writes litellm.generated.yaml, prints key env names
for k in $KEYS; do
  if [ -n "${UPSTREAM_BASE:-}" ]; then export "$k=${!k:-dummy}"; fi
  [ -n "${!k:-}" ] || { echo "set $k (needed by a deployment selected in proxy/models.yaml)" >&2; exit 1; }
done
export FAIRNESS_LOG="${FAIRNESS_LOG:-$PWD/proxy_calls.jsonl}"
# Listen only where task containers can reach it:
#  macOS (Docker Desktop): containers reach the Mac's loopback via host.docker.internal.
#  Linux: the docker0 bridge address (usually 172.17.0.1).
if [ -z "${HOST:-}" ]; then
  if [ "$(uname -s)" = Darwin ]; then
    HOST=127.0.0.1
  else
    HOST=$( (ip -4 addr show docker0 2>/dev/null || true) | awk '/inet /{print $2}' | cut -d/ -f1)
  fi
fi
exec litellm --config litellm.generated.yaml --host "${HOST:-0.0.0.0}" --port "${PORT:-4000}"
