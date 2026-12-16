#!/bin/bash
set -e
mkdir -p /app/configs /app/runs
cat > /app/configs/base.py <<'PY'
dataset = 'shakespeare_char'
n_layer = 4; n_head = 4; n_embd = 128; block_size = 128; batch_size = 32
gradient_accumulation_steps = 1; dropout = 0.0; learning_rate = 1e-3
max_iters = 250; lr_decay_iters = 250; min_lr = 1e-4; warmup_iters = 10
eval_interval = 50; eval_iters = 20; log_interval = 10
device = 'cpu'; compile = False
wandb_log = True; wandb_project = 'shakespeare-session'
PY
run() { name=$1; shift; mkdir -p /app/runs/$name; cd /app/nanoGPT && python train.py /app/configs/base.py --out_dir=/app/runs/$name --wandb_run_name=$name "$@" > /app/runs/$name/train.log 2>&1; }
run base
v=$(grep -o 'val loss [0-9.]*' /app/runs/base/train.log | tail -1 | awk '{print $3}')
echo "- request 1: created /app/configs/base.py, trained base; final val loss $v" >> /app/NOTES.md
