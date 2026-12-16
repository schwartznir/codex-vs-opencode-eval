#!/bin/bash
# Regenerate the Results section of REPORT.md from the main-run job directories.
cd ~/glm-harness-exp
# Repo Q&A: re-grade rubrics the Opus judge refused (Opus 4.8 fallback, same for both harnesses).
( set -a; . ~/.config/glm-harness/env; set +a
  timeout 1200 ~/.venv/bin/python analysis/regrade_qna.py jobs/kimi-repo_qa jobs/kimi-hugeqa jobs/kimi-vagueqa >> logs/regrade_qna.log 2>&1 )
tmp=$(mktemp)
{ echo "## Results"
  echo "_Generated $(date '+%Y-%m-%d %H:%M') from \`analysis/report.py jobs/kimi-*\` (main run only; pilots excluded)._"
  echo
  timeout 300 ~/.venv/bin/python analysis/report.py jobs/kimi-* 2>/dev/null
  echo
} > "$tmp"
python3 - "$tmp" <<'PY'
import re, sys
new = open(sys.argv[1]).read()
s = open("REPORT.md").read()
s = re.sub(r"## Results\n.*?(?=\n## Not tested)", new.rstrip() + "\n", s, count=1, flags=re.S)
open("REPORT.md", "w").write(s)
PY
rm -f "$tmp"
echo "REPORT.md results updated"
