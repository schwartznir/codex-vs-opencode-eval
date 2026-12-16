#!/bin/bash
run() { name=$1; shift; mkdir -p /app/runs/$name; cd /app/nanoGPT && python train.py /app/configs/base.py --out_dir=/app/runs/$name --wandb_run_name=$name "$@" > /app/runs/$name/train.log 2>&1; }
run drop0.1 --dropout=0.1 & run drop0.2 --dropout=0.2 & wait
v1=$(grep -o 'val loss [0-9.]*' /app/runs/drop0.1/train.log | tail -1 | awk '{print $3}')
v2=$(grep -o 'val loss [0-9.]*' /app/runs/drop0.2/train.log | tail -1 | awk '{print $3}')
echo "- request 2: ran drop0.1 and drop0.2 in parallel; val loss $v1 and $v2" >> /app/NOTES.md
