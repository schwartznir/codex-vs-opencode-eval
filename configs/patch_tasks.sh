#!/bin/bash
# Harness-neutral fixes to downloaded tasks (run after `harbor download`; idempotent).
# Both fixes treat Codex and OpenCode identically. Versions must match configs/proxy_jobs.py.
#
# swe-rebench-07-2026 (found in the pilot, 2026-12-05):
#  1. Agents use the image's own Node. Harbor's installers otherwise install Node 22 via nvm,
#     put it first on the agent's PATH and symlink it over /usr/local/bin/node. On JS repos the
#     agent then runs `npm install`/`npm rebuild` under a different Node than the tests use, and
#     native modules (e.g. better-sqlite3) stop loading at grading time -> reward 0 regardless of
#     the fix. Pre-installing both agents at the requested versions with the image's npm makes
#     Harbor skip its install (is_requested_version_installed). Only when npm exists and Node>=20.
#  2. Fallback install path: every image sets XDG_CONFIG_HOME=/workspace/.config, so nvm would
#     install under /workspace/.config/nvm while both Harbor scripts source $HOME/.nvm/nvm.sh
#     ("NVM failed to load" for both agents). Pin and create NVM_DIR.
set -euo pipefail
CODEX=0.174.0
OPENCODE=2.4.5
cd "$(dirname "$0")/../tasks"
n1=0; n2=0
for f in swe-rebench-07-2026/*/environment/Dockerfile; do
  if ! grep -q '^ENV NVM_DIR=' "$f"; then
    printf 'ENV NVM_DIR=/root/.nvm\nRUN mkdir -p /root/.nvm\n' >> "$f"; n1=$((n1+1))
  fi
  if ! grep -q 'harbor-preinstall-agents' "$f"; then
    cat >> "$f" <<EOF
# harbor-preinstall-agents: both agents installed with the image's own Node (see configs/patch_tasks.sh)
RUN if command -v npm >/dev/null 2>&1 && [ "\$(node -p 'process.versions.node.split(".")[0]')" -ge 20 ]; then \\
      npm install -g --no-audit --no-fund @openai/codex@$CODEX && \\
      npm install --prefix /root/.harbor/agents/opencode-v2 --no-audit --no-fund @opencode/cli@$OPENCODE ; \\
    fi
EOF
    n2=$((n2+1))
  fi
done
echo "swe-rebench: NVM_DIR fix added to $n1, agent pre-install added to $n2 Dockerfiles"

# researchcodebench (found in the Kimi pilot, 2026-12-05):
#  3. Every test.sh copies /tests/code_inject.py, but the task ships code_snippet_insert.py, so the
#     agent's answer is never injected and every agent scores 0.
#  4. The insert script picks a different parser per harness by log file name (codex.txt first,
#     opencode.txt = OpenCode 1.x format; OpenCode 2.x writes opencode-v2.txt). Grade both
#     harnesses the same way: Harbor's standard trajectory.json, last agent message that
#     contains a ```python block (the format the instruction asks for), else last non-empty one.
n3=0
for d in researchcodebench/*/tests; do
  if grep -q 'cp /tests/code_inject.py' "$d/test.sh"; then
    sed -i 's#cp /tests/code_inject.py \.#cp /tests/code_snippet_insert.py code_inject.py#' "$d/test.sh"; n3=$((n3+1))
  fi
  python3 - "$d/code_snippet_insert.py" <<'PY'
import sys, re
p = sys.argv[1]; s = open(p).read()
if "harbor-uniform-grading" in s:
    sys.exit(0)
s = re.sub(r"agent_output_locations = \[.*?\]\n",
           "agent_output_locations = ['/logs/agent/trajectory.json']  # harbor-uniform-grading: same parser for every harness\n",
           s, count=1, flags=re.S)
old = """            try:
                if agent_name == 'openhands':
                    raw_content = agent_responses[-2]
                else:
                    raw_content = agent_responses[-1]"""
new = """            try:  # harbor-uniform-grading: last agent message with a python block, else last non-empty
                texts = [m if isinstance(m, str) else json.dumps(m) for m in agent_responses if m]
                with_code = [t for t in texts if '```python' in t]
                raw_content = (with_code or texts)[-1]"""
assert old in s, p
s = s.replace(old, new)
open(p, "w").write(s)
PY
done
echo "researchcodebench: injection file name fixed in $n3 test.sh; uniform trajectory.json grading applied"

# swe-pair (found in the second Kimi pilot, 2026-12-05):
#  5. [agent] network_mode = "no-network" cuts both agents off from the model API. An allowlist (model
#     proxy only) was tried first, but Harbor's egress sidecar (gost) drops any connection that waits >15 s
#     for a response, i.e. nearly every call to the congested free NIM endpoint, for both harnesses.
#     Use "public", the same as the bug-fix (swe-rebench) and feature (featurebench) tasks.
n5=0
for f in swe-pair/*/task.toml; do
  if python3 - "$f" <<'PY'
import re, sys
p = sys.argv[1]; s = open(p).read()
m = re.search(r'(\[agent\][^\[]*?)network_mode = "no-network"', s, re.S)
if not m:
    sys.exit(1)
s = s[:m.start()] + m.group(1) + 'network_mode = "public"' + s[m.end():]
open(p, "w").write(s)
PY
  then n5=$((n5+1)); fi
done
echo "swe-pair: agent network set to public in $n5 tasks"
