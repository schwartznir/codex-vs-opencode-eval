#!/bin/bash
# Liveness of every running trial container: is the agent working, waiting, or stuck?
#   analysis/live.sh          table of running trials
#   analysis/live.sh --alerts only lines that need action (idle > IDLE_MIN, connection errors)
# Reads the agent's live log inside the container (/logs/agent/*.txt is only copied out at the end).
IDLE_MIN=${IDLE_MIN:-10}
alerts=${1:-}
now=$(date +%s)
for c in $(docker ps --format '{{.Names}}' | grep -- '__env-main-1$'); do
  trial=${c%__env-main-1}
  info=$(timeout 20 docker exec "$c" bash -c '
    f=$(ls -t /logs/agent/*.txt 2>/dev/null | head -1)
    if [ -z "$f" ]; then echo "nolog 0 setup"; exit; fi
    m=$(find /logs/agent -type f -exec stat -c %Y {} + 2>/dev/null | sort -n | tail -1); m=${m:-0}   # newest write anywhere (subagents too); stat works on BusyBox too
    conn=$(tail -c 4000 "$f" | grep -c -E "Reconnecting|ETIMEDOUT|ECONNREFUSED|Connection failed|Unable to connect")
    last=$(tail -n 1 "$f" | grep -o "\"type\":\"[a-z_.]*\"" | head -1 | cut -d\" -f4)
    echo "$(basename $f .txt) $m $conn ${last:-?}"' 2>/dev/null)
  set -- $info
  agent=${1:-?}; mtime=${2:-0}; conn=${3:-0}; last=${4:-?}
  idle=$(( (now - mtime) / 60 )); [ "$mtime" = 0 ] && idle=-1
  ip=$(timeout 10 docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$c")
  line="$trial agent=$agent idle_min=$idle last_event=$last conn_errors=$conn ip=$ip"
  if [ "$alerts" = --alerts ]; then
    if [ "$conn" -gt 0 ]; then echo "ALERT conn: $line"; elif [ "$idle" -ge "$IDLE_MIN" ]; then echo "ALERT idle: $line"; fi
  else
    echo "$line"
  fi
done
