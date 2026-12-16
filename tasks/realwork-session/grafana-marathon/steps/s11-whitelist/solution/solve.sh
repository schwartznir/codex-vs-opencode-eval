#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS-2.md <<'MD'
## Request 11
TL;DR: [security] data_source_proxy_whitelist, enforced in the datasource proxy.

Read at pkg/setting/setting.go:1573, enforced at pkg/api/pluginproxy/ds_proxy.go:395.

MD
echo '- request 11: answered' >> /work/LOG.md
