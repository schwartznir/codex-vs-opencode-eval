#!/bin/bash
mkdir -p /work
{ echo '## Request 15'; echo 'TL;DR: every [auth.generic_oauth] setting and its default (conf/defaults.ini:1).'; echo; awk '/^\[auth\.generic_oauth\]/{f=1;next} /^\[/{f=0} f && /^[a-z_0-9.]+ *=/{print "- " $0}' /app/conf/defaults.ini; echo; } >> /work/ANSWERS-2.md
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 15: answered' >> /work/LOG-2.md
