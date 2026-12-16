#!/bin/bash
# Run Harbor jobs one after another on the Docker host, through the fairness proxy.
#   ./run_jobs.sh pilot                       # the pilot
#   ./run_jobs.sh glm-bugfix kimi-paper ...   # named jobs (configs/jobs/<name>.yaml)
#   ./run_jobs.sh main                        # every main job, feature images last
# Needs the proxy running (logs/run_proxy.sh in tmux) and keys in ~/.config/glm-harness/env.
# After each job, removes the Docker images that job pulled or built (never images that were
# already on the host before the job started), so one large feature image is on disk at a time.
set -uo pipefail
cd "$(dirname "$0")"
. ~/.config/glm-harness/env
export PATH="$HOME/.venv/bin:$PATH" PYTHONPATH=.
# repo_qa graders read these if the job-level verifier env is not applied (task.toml templates).
export OPENAI_API_KEY="$LITELLM_MASTER_KEY" OPENAI_API_BASE="http://172.17.0.1:4100/v1" EVAL_MODEL="claude-opus-5-5"
mkdir -p logs
curl -s -m 5 http://172.17.0.1:4100/health/liveliness | grep -q alive || { echo "proxy not answering on :4100" >&2; exit 1; }
# Task containers get their own compose networks (172.x or 192.168.x pools): check the proxy is
# reachable from fresh networks like the ones Harbor will create, else every trial hangs.
for i in 1 2 3; do
  net=glm-preflight-$i; docker network create $net >/dev/null
  ok=$(docker run --rm --network $net curlimages/curl -s -m 8 http://172.17.0.1:4100/health/liveliness)
  sub=$(docker network inspect -f "{{range .IPAM.Config}}{{.Subnet}}{{end}}" $net); docker network rm $net >/dev/null
  echo "$ok" | grep -q alive || { echo "proxy unreachable from docker network $sub (firewall?)" >&2; exit 1; }
done

if [ "${1:-}" = main ]; then
  set -- $(cd configs/jobs && ls *.yaml | grep -v -e '^pilot' -e feature | sed 's/\.yaml$//') \
         $(cd configs/jobs && ls *feature*.yaml | sed 's/\.yaml$//')
fi
for name in "$@"; do
  cfg="configs/jobs/$name.yaml"
  [ -f "$cfg" ] || { echo "no $cfg" >&2; continue; }
  before=$(docker images -q --no-trunc | sort -u)
  echo "=== $(date '+%F %T') start $name (disk free $(df -h / | awk 'NR==2{print $4}'))" | tee -a logs/run_jobs.log
  harbor run -c "$cfg" > "logs/$name.log" 2>&1
  echo "=== $(date '+%F %T') end $name rc=$?" | tee -a logs/run_jobs.log
  after=$(docker images -q --no-trunc | sort -u)
  new=$(comm -13 <(echo "$before") <(echo "$after"))
  keep=$(docker images -q --no-trunc realwork-ml)   # shared base image of the realwork tasks: never removed
  [ -n "$keep" ] && new=$(echo "$new" | grep -v -F "$keep" || true)
  [ -n "$new" ] && docker rmi -f $new >/dev/null 2>&1
  docker image prune -f >/dev/null 2>&1      # dangling layers left by removed task images
done
