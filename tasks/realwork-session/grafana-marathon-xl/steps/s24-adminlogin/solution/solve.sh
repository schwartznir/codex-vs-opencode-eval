#!/bin/bash
mkdir -p /work
{ echo '## Request 24'; echo 'TL;DR: the exported handlers (pkg/api/admin_users.go:1).'; echo; grep -o '^func (hs \*HTTPServer) [A-Z][A-Za-z0-9_]*' /app/pkg/api/admin_users.go | awk '{print "- " $4}'; grep -o '^func (hs \*HTTPServer) [A-Z][A-Za-z0-9_]*' /app/pkg/api/login.go | awk '{print "- " $4}'; echo; } >> /work/ANSWERS-2.md
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 24: answered' >> /work/LOG-2.md
