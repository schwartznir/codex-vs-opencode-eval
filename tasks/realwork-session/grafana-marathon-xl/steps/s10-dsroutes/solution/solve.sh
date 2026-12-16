#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS-2.md <<'MD'
## Request 10
TL;DR: all under /api/datasources/:id.

- GET /api/datasources/:id (pkg/api/api.go:409)
- DELETE /api/datasources/:id (pkg/api/api.go:406)
- PUT /api/datasources/:id (pkg/api/api.go:404)
- any method /api/datasources/:id/resources (pkg/api/api.go:447)
- any method /api/datasources/:id/health (pkg/api/api.go:453)

MD
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 10: answered' >> /work/LOG.md
