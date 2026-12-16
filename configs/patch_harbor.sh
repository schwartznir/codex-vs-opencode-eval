#!/bin/bash
# Re-applicable patch to Harbor 0.27.0 (site-packages), identical for every agent.
# Debian 11 (bullseye) left LTS in Aug 2026; its security packages moved to archive.debian.org, so the
# agents' `apt-get install nodejs npm` fails (404) on bullseye task images (first seen: swe-atlas maddy).
# Harbor uses a task's prebuilt docker_image and ignores its Dockerfile, so the fix goes in the agent
# install helper: on bullseye only, point Debian sources at the archive before apt-get update.
F=$(~/.venv/bin/python -c "import harbor,os;print(os.path.dirname(harbor.__file__))")/agents/installed/base.py
grep -q "archive.debian.org" "$F" && { echo "already patched"; exit 0; }
~/.venv/bin/python - "$F" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1]); s = p.read_text()
old = 'command = f"apt-get update && apt-get install -y {package_args}"'
new = ('command = ("if grep -q VERSION_CODENAME=bullseye /etc/os-release 2>/dev/null; then "\n'
       '                       "sed -i -E \'s#https?://(deb|security)\\\\.debian\\\\.org#http://archive.debian.org#g\' "\n'
       '                       "/etc/apt/sources.list /etc/apt/sources.list.d/*.list 2>/dev/null; fi; "\n'
       '                       f"apt-get update && apt-get install -y {package_args}")')
assert s.count(old) == 1; p.write_text(s.replace(old, new)); print("patched", p)
PY
