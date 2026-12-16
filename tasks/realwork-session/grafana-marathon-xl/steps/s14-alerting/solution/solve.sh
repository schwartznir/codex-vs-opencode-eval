#!/bin/bash
mkdir -p /work
{ echo '## Request 14'; echo 'TL;DR: every [unified_alerting] setting and its default (conf/defaults.ini:1).'; echo; awk '/^\[unified_alerting\]/{f=1;next} /^\[/{f=0} f && /^[a-z_0-9.]+ *=/{print "- " $0}' /app/conf/defaults.ini; echo; } >> /work/ANSWERS-2.md
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 14: answered' >> /work/LOG-2.md
