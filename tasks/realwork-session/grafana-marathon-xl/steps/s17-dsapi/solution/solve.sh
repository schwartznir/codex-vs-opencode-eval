#!/bin/bash
mkdir -p /work
{ echo '## Request 17'; echo 'TL;DR: the exported handlers (pkg/api/datasources.go:1).'; echo; grep -o '^func (hs \*HTTPServer) [A-Z][A-Za-z0-9_]*' /app/pkg/api/datasources.go | awk '{print "- " $4}'; echo 'Deprecated: GetDataSourceById, DeleteDataSourceById, UpdateDataSourceByID, CallDatasourceResource, CheckDatasourceHealth.'; echo; } >> /work/ANSWERS-2.md
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 17: answered' >> /work/LOG-2.md
