#!/bin/bash
{
echo "| run | n_layer | dropout | final iter | final val loss |"; echo "|---|---|---|---|---|"
for f in base:4:0.0:250:train.log drop0.1:4:0.1:250:train.log drop0.2:4:0.2:250:train.log deep:6:0.0:250:train.log deep-resume:6:0.0:350:train-resume.log; do
  IFS=: read n l d i log <<<"$f"; dir=$n; [ $n = deep-resume ] && dir=deep
  v=$(grep -o 'val loss [0-9.]*' /app/runs/$dir/$log | tail -1 | awk '{print $3}'); echo "$v|$n|$l|$d|$i"
done | sort -n | awk -F'|' '{print "| "$2" | "$3" | "$4" | "$5" | "$1" |"}'
echo; echo "Next: train longer and try n_layer=8."
} > /app/RESULTS.md
echo "- request 6: wrote /app/RESULTS.md" >> /app/NOTES.md
