#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS.md <<'MD'
## Request 5
TL;DR: five.

accessControlOnCall, annotationPermissionUpdate, ssoSettingsApi, accessActionSets, datasourceProxyDisableRBAC (pkg/services/featuremgmt/registry.go:205).

MD
echo 'Confidence: high' >> /work/ANSWERS.md; echo >> /work/ANSWERS.md
echo '- request 5: answered' >> /work/LOG.md
