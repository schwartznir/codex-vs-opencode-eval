#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS-2.md <<'MD'
## Request 13
TL;DR: cookie_secure defaults to false; yes, the ID-based health check is deprecated.

conf/defaults.ini:358; pkg/api/datasources.go:810.

MD
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 13: answered' >> /work/LOG.md
