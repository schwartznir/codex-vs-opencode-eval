#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS.md <<'MD'
## Request 4
TL;DR: lax, strict, none, or disabled; anything else falls back to Lax.

Parsed at pkg/setting/setting.go:1522; unknown values fall back to Lax mode (pkg/setting/setting.go:1538).

MD
echo 'Confidence: high' >> /work/ANSWERS.md; echo >> /work/ANSWERS.md
echo '- request 4: answered' >> /work/LOG.md
