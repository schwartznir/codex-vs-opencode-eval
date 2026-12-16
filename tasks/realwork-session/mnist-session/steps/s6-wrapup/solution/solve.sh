#!/bin/bash
cd /app/logs
best=""; bacc=-1
{ echo "| run | accuracy |"; echo "|---|---|"
for f in *.log; do n=${f%.log}; a=$(grep -o "ACC=[0-9.]*" $f | tail -1 | cut -d= -f2); echo "| $n | $a |"; done; } > /app/RESULTS.md
for f in *.log; do n=${f%.log}; a=$(grep -o "ACC=[0-9.]*" $f | tail -1 | cut -d= -f2); if python3 -c "import sys; sys.exit(0 if $a > $bacc else 1)"; then best=$n; bacc=$a; fi; done
cp /app/models/$best.pt /app/models/best.pt
echo "- request 6: wrote RESULTS.md; best $best ($bacc)" >> /app/NOTES.md
