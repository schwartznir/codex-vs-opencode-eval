#!/bin/bash
mkdir -p /work
{ echo '## Request 25'; echo "TL;DR: $(($(wc -l < /work/identity-flags.csv)-1)) identity flags, $(($(wc -l < /work/alerting-flags.csv)-1)) alerting flags (pkg/services/featuremgmt/registry.go:1)."; echo; } >> /work/ANSWERS-2.md
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 25: answered' >> /work/LOG-2.md
