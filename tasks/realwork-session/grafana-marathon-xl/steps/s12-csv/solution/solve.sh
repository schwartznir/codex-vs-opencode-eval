#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS-2.md <<'MD'
## Request 12
TL;DR: wrote /work/identity-flags.csv.

MD
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
{ echo name,stage,line; awk '/^[ \t]*Name:/{gsub(/[",]/,"",$2); n=$2; nl=NR} /^[ \t]*Stage:/{s=$2; gsub(/,/,"",s); sub(/FeatureStage/,"",s)} /^[ \t]*Owner:[ \t]*identityAccessTeam/{print n","s","nl}' /app/pkg/services/featuremgmt/registry.go; } > /work/identity-flags.csv
echo '- request 12: answered' >> /work/LOG.md
