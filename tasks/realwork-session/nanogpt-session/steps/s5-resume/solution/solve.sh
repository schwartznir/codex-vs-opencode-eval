#!/bin/bash
cd /app/nanoGPT && python train.py /app/configs/base.py --n_layer=6 --out_dir=/app/runs/deep --wandb_run_name=deep-resume --init_from=resume --max_iters=350 > /app/runs/deep/train-resume.log 2>&1
v=$(grep -o 'val loss [0-9.]*' /app/runs/deep/train-resume.log | tail -1 | awk '{print $3}')
echo "- request 5: resumed deep to iteration 350; val loss $v" >> /app/NOTES.md
