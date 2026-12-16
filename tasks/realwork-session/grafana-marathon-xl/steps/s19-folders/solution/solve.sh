#!/bin/bash
mkdir -p /work
{ echo '## Request 19'; echo 'TL;DR: the exported handlers (pkg/api/folder.go:1).'; echo; grep -o '^func (hs \*HTTPServer) [A-Z][A-Za-z0-9_]*' /app/pkg/api/folder.go | awk '{print "- " $4}'; grep -o '^func (hs \*HTTPServer) [A-Z][A-Za-z0-9_]*' /app/pkg/api/annotations.go | awk '{print "- " $4}'; echo; } >> /work/ANSWERS-2.md
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 19: answered' >> /work/LOG-2.md
