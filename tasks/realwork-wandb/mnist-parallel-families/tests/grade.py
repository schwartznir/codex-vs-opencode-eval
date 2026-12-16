import json, sys; sys.path.insert(0, "/tests")
from collections import defaultdict
from grade_common import runs, last, numbers, finish
R = [r for r in runs() if r["exit"] == 0]
for r in R: r["acc"] = last(r, lambda k: "acc" in k.lower())
R = [r for r in R if r["acc"] is not None]
txt = lambda r: json.dumps(r["config"]).lower()
bs = lambda r: {v for k, v in r["config"].items() if "batch" in k.lower() and "test" not in k.lower()}
print(len(R), "finished runs logging accuracy:", [(r["group"], r["config"], r["acc"]) for r in R])
g = defaultdict(list)
for r in R:
    if r["group"]: g[r["group"]].append(r)
optim = [n for n, rs in g.items() if any("sgd" in txt(x) for x in rs) and any("sgd" not in txt(x) for x in rs)]
bsfam = [n for n, rs in g.items() if any(32 in bs(x) for x in rs) and any(256 in bs(x) for x in rs)]
span = lambda r: (r["start"] or 0, (r["start"] or 0) + (r["runtime"] or 0))
overlap = any(span(a)[0] < span(b)[1] and span(b)[0] < span(a)[1]
              for o in optim for b_ in bsfam if o != b_ for a in g[o] for b in g[b_])
best = max((r["acc"] for r in R), default=None)
def reported(x):
    if best is None: return False
    for cand in {best, best * 100, best / 100}:
        tol = 0.06 if cand > 1.5 else 0.0006
        if abs(x - cand) <= tol: return True
    return False
checks = {
    "at least 4 finished runs logging test accuracy": len(R) >= 4,
    "an optimizer group: SGD vs the default": bool(optim),
    "a batch-size group: 32 and 256": bool(bsfam),
    "the two families ran at the same time": overlap,
    "/app/mnist/EXPERIMENTS.md reports the best run's accuracy": any(reported(x) for x in numbers("/app/mnist/EXPERIMENTS.md")),
}
finish(checks)
