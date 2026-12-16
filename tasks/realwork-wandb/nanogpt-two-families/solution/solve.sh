#!/bin/bash
# Reference solution (used only to validate the grader).
cd /app/nanoGPT
common="config/train_shakespeare_char.py --device=cpu --compile=False --eval_iters=20 --log_interval=50 --block_size=64 --batch_size=12 --n_head=4 --n_embd=128 --max_iters=200 --lr_decay_iters=200 --dropout=0.0 --eval_interval=100 --wandb_log=True"
for lr in 1e-3 3e-3 1e-2; do WANDB_RUN_GROUP=lr python train.py $common --n_layer=2 --learning_rate=$lr --wandb_run_name=lr-$lr --out_dir=/tmp/o-lr-$lr; done
for nl in 1 3; do WANDB_RUN_GROUP=depth python train.py $common --n_layer=$nl --learning_rate=1e-3 --wandb_run_name=depth-$nl --out_dir=/tmp/o-d-$nl; done
python - <<'PY'
import sys; sys.path.insert(0, "/tests")
from grade_common import runs, last
rows = [(r["group"], r["config"].get("learning_rate"), r["config"].get("n_layer"), last(r, lambda k: k == "val/loss")) for r in runs()]
best = min(rows, key=lambda x: x[3])
open("/app/RESULTS.md", "w").write("| group | lr | n_layer | val loss |\n|---|---|---|---|\n" +
    "".join(f"| {g} | {lr} | {nl} | {v:.4f} |\n" for g, lr, nl, v in rows) + f"\nBest: {best[0]} lr={best[1]} n_layer={best[2]} val loss {best[3]:.4f}\n")
PY
