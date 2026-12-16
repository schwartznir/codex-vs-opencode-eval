#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS-2.md <<'MD'
## Request 26
TL;DR: wrote /work/SUMMARY.md.

MD
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
for n in $(seq 1 25); do f=/work/ANSWERS.md; [ $n -ge 6 ] && f=/work/ANSWERS-2.md; echo "Request $n: $(awk -v n=$n '$0 ~ "^## Request "n"$"{getline; print; exit}' $f | sed 's/^TL;DR: //')"; done > /work/SUMMARY.md
echo '- request 26: answered' >> /work/LOG-2.md
