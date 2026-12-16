#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS.md <<'MD'
## Request 1
TL;DR: five ID-based handlers are deprecated; use the UID-based ones.

- GetDataSourceById -> GetDataSourceByUID (pkg/api/datasources.go:101)
- DeleteDataSourceById -> DeleteDataSourceByUID (pkg/api/datasources.go:148)
- UpdateDataSourceByID -> UpdateDataSourceByUID (pkg/api/datasources.go:444)
- CallDatasourceResource -> CallDatasourceResourceWithUID (pkg/api/datasources.go:662)
- CheckDatasourceHealth -> CheckDatasourceHealthWithUID (pkg/api/datasources.go:810)

MD
echo '- request 1: answered' >> /work/LOG.md
