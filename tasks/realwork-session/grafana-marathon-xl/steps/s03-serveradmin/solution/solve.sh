#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS.md <<'MD'
## Request 3
TL;DR: 11 routes (pkg/api/api.go:109).

- GET /configuration
- GET /live
- GET /live/pipeline
- GET /live/cloud
- POST /api/admin/encryption/rotate-data-keys (pkg/api/api.go:568)
- POST /api/admin/encryption/reencrypt-data-keys
- POST /api/admin/encryption/reencrypt-secrets
- POST /api/admin/encryption/rollback-secrets
- POST /api/admin/encryption/migrate-secrets/to-plugin
- POST /api/admin/encryption/migrate-secrets/from-plugin
- POST /api/admin/encryption/delete-secretsmanagerplugin-secrets
- PUT /api/admin/users/:id/permissions (pkg/api/api.go:588)

MD
echo '- request 3: answered' >> /work/LOG.md
