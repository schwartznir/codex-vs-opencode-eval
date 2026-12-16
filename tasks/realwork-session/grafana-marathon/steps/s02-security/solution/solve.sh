#!/bin/bash
mkdir -p /work
{ echo '## Request 2'; echo 'TL;DR: every [security] setting and its default (conf/defaults.ini:325).'; echo; awk '/^\[security\]/{f=1;next} /^\[/{f=0} f && /^[a-z_]+ *=/{print "- " $0}' /app/conf/defaults.ini; echo; } >> /work/ANSWERS.md
echo '- request 2: answered' >> /work/LOG.md
