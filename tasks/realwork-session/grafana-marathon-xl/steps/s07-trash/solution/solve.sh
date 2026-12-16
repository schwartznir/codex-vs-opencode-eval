#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS-2.md <<'MD'
## Request 7
TL;DR: PATCH /api/dashboards/uid/:uid/trash, org Admin only, only with the dashboardRestore feature flag.

pkg/api/api.go:475 (reqOrgAdmin), gated at pkg/api/api.go:474.

MD
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 7: answered' >> /work/LOG.md
