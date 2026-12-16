#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS-2.md <<'MD'
## Request 6
TL;DR: POST /api/dashboards/uid/:uid/restore, needs dashboards:write.

Registered at pkg/api/api.go:471 with ActionDashboardsWrite (dashboards:write); also /api/dashboards/id/:dashboardId/restore (pkg/api/api.go:498).

MD
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 6: answered' >> /work/LOG.md
