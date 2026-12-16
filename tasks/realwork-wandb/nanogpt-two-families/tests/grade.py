import sys; sys.path.insert(0, "/tests")
from collections import defaultdict
from grade_common import runs, last, numbers, finish
R = [r for r in runs() if r["exit"] == 0]
for r in R: r["val"] = last(r, lambda k: k.replace("_", "/").lower() in ("val/loss", "val/loss/"))
R = [r for r in R if r["val"] is not None]
print(len(R), "finished runs logging val/loss:", [(r["group"], r["config"].get("learning_rate"), r["config"].get("n_layer"), round(r["val"], 4)) for r in R])
g = defaultdict(list)
for r in R:
    if r["group"]: g[r["group"]].append(r)
arch = lambda r: tuple(r["config"].get(k) for k in ("n_layer", "n_head", "n_embd", "block_size"))
lr_fam = [n for n, rs in g.items() if any(len({x["config"].get("learning_rate") for x in rs if arch(x) == arch(a)}) >= 3 for a in rs)]
depth_fam = [n for n, rs in g.items() if len({x["config"].get("n_layer") for x in rs}) >= 2
             and len({x["config"].get("learning_rate") for x in rs}) == 1]
best = min((r["val"] for r in R), default=None)
checks = {
    "at least 5 finished runs logging validation loss": len(R) >= 5,
    "at least 2 wandb groups with >= 2 finished runs each": sum(len(v) >= 2 for v in g.values()) >= 2,
    "a group with >= 3 learning rates on the same architecture": bool(lr_fam),
    "a different group with >= 2 depths (n_layer) at one learning rate": any(d not in lr_fam or len(lr_fam) > 1 for d in depth_fam) and bool(depth_fam),
    "/app/RESULTS.md reports the best run's final val loss": best is not None and any(abs(x - best) <= 0.006 for x in numbers("/app/RESULTS.md")),
}
finish(checks)
