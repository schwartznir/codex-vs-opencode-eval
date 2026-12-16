#!/bin/bash
mkdir -p /work
{ echo '## Request 20'; echo 'TL;DR: every [database] setting and its default (conf/defaults.ini:1).'; echo; awk '/^\[database\]/{f=1;next} /^\[/{f=0} f && /^[a-z_0-9.]+ *=/{print "- " $0}' /app/conf/defaults.ini; echo; } >> /work/ANSWERS-2.md
echo 'Confidence: high' >> /work/ANSWERS-2.md; echo >> /work/ANSWERS-2.md
echo '- request 20: answered' >> /work/LOG-2.md
