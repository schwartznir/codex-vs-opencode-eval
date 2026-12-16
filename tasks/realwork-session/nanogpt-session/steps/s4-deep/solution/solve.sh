#!/bin/bash
mkdir -p /app/runs/deep; cd /app/nanoGPT && python train.py /app/configs/base.py --n_layer=6 --out_dir=/app/runs/deep --wandb_run_name=deep > /app/runs/deep/train.log 2>&1
v=$(grep -o 'val loss [0-9.]*' /app/runs/deep/train.log | tail -1 | awk '{print $3}')
echo "- request 4: trained deep (n_layer=6); val loss $v" >> /app/NOTES.md
