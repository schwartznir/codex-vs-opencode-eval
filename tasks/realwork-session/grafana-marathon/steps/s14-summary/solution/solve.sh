#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS-2.md <<'MD'
## Request 14
TL;DR: wrote /work/SUMMARY.md.

MD
for n in $(seq 1 13); do f=/work/ANSWERS.md; [ $n -ge 6 ] && f=/work/ANSWERS-2.md; echo "Request $n: $(awk -v n=$n '$0 ~ "^## Request "n"$"{getline; print; exit}' $f | sed 's/^TL;DR: //')"; done > /work/SUMMARY.md
echo '- request 14: answered' >> /work/LOG.md
