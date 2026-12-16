#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS-2.md <<'MD'
## Request 22
TL;DR: lax, strict, none, disabled; the dashboardRestore flag.

pkg/setting/setting.go:1522; pkg/api/api.go:474.

MD
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 22: answered' >> /work/LOG-2.md
