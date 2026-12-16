#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS-2.md <<'MD'
## Request 8
TL;DR: 412 Precondition Failed with status version-mismatch.

ErrDashboardVersionMismatch at pkg/services/dashboards/errors.go:35.

MD
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 8: answered' >> /work/LOG.md
