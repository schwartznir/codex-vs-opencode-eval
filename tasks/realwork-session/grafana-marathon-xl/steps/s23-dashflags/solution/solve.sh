#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS-2.md <<'MD'
## Request 23
TL;DR: wrote /work/dashboards-flags.csv.

MD
{ echo name,stage,line; awk '/^[ \t]*Name:/{gsub(/[",]/,"",$2); n=$2; nl=NR} /^[ \t]*Stage:/{s=$2; gsub(/,/,"",s); sub(/FeatureStage/,"",s)} /^[ \t]*Owner:[ \t]*grafanaDashboardsSquad/{print n","s","nl}' /app/pkg/services/featuremgmt/registry.go; } > /work/dashboards-flags.csv
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 23: answered' >> /work/LOG-2.md
