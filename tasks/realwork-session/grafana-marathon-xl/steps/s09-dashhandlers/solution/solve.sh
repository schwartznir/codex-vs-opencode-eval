#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS-2.md <<'MD'
## Request 9
TL;DR: 13 exported handlers.

GetDashboard (pkg/api/dashboard.go:87), RestoreDeletedDashboard, SoftDeleteDashboard, DeleteDashboardByUID, HardDeleteDashboardByUID, PostDashboard, GetHomeDashboard, GetDashboardVersions, GetDashboardVersion, CalculateDashboardDiff, RestoreDashboardVersion, GetDashboardTags, GetDashboardUIDs.

MD
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 9: answered' >> /work/LOG.md
