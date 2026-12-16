#!/usr/bin/env python3
"""Pick the task subsets for the Codex-vs-OpenCode comparison and write configs/task_selection.json.

Four use cases, each a public Harbor dataset downloaded into tasks/ (see README):
  bugfix   ibragim-badertdinov/swe-rebench-07-2026  fix a real GitHub issue, hidden tests
  feature  featurebench/featurebench-lite           implement a feature in a real repo, repo tests
  repo_qa  scale-ai/swe-atlas-qna                   answer deep questions about a codebase, LLM judge
  paper    researchcodebench@1.0                    implement code described in a paper, tests

Subsets fit one 4-core / 15 GB / ~60 GB-free Docker host and use a fixed seed, so the choice is
reproducible and made before any result is seen. Exclusions and reasons go into the JSON so the
report can state them. The first task of each family is the pilot task.

  python3 configs/select_tasks.py [--per-family 12] [--seed 0]
"""

import argparse
import csv
import json
import random
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks"
OUT = ROOT / "configs" / "task_selection.json"
SIZES = ROOT / "configs" / "swe_rebench_image_sizes.tsv"   # task, compressed GB, image

FAMILIES = {
    "bugfix": "swe-rebench-07-2026",
    "feature": "featurebench-lite",
    "repo_qa": "swe-atlas-qna",
    "paper": "researchcodebench",
    "multitask": "swe-pair",                          # two real bugs behind one report
    "longhorizon": "long-horizon-terminal-bench-2.0",  # multi-hour sessions
}
# long-horizon TB2: only coding-relevant categories, plus the paper-reproduction tasks.
LH_CATEGORIES = ("software-engineering", "engineering-regression", "engineering-architecture")
# featurebench-lite images are 10-19 GB compressed: keep repos whose one image serves several
# tasks and run them one image at a time (run_all.sh prunes images between groups).
FEATURE_REPOS = ("mlflow", "seaborn", "pandas")
# swe-atlas-qna: the two largest images, which also ask for 16 CPUs.
QA_EXCLUDE_REPOS = ("Automattic_wp-calypso", "grafana_grafana")
REBENCH_MAX_GB = 1.2     # compressed image size cap for swe-rebench tasks


def base_image(task_dir: Path) -> str:
    for line in (task_dir / "environment" / "Dockerfile").read_text().splitlines():
        if line.upper().startswith("FROM "):
            return line.split()[1].split("@")[0]
    return ""


def tasks(family: str) -> list[Path]:
    return sorted(p for p in (TASKS / FAMILIES[family]).iterdir() if (p / "task.toml").exists())


def spread(groups: dict, n: int, rng: random.Random) -> list[str]:
    """Round-robin over groups (repos/papers) in a seeded order, so no group dominates."""
    keys = sorted(groups)
    rng.shuffle(keys)
    for k in keys:
        groups[k] = sorted(groups[k])
        rng.shuffle(groups[k])
    out, i = [], 0
    while len(out) < n and any(groups[k] for k in keys):
        k = keys[i % len(keys)]
        if groups[k]:
            out.append(groups[k].pop())
        i += 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-family", type=int, default=12)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    n = args.per_family + 1                          # +1 pilot task
    sel, notes = {}, {}

    sizes = {r[0]: float(r[1]) for r in csv.reader(SIZES.open(), delimiter="\t") if r[1] != "NA"}
    groups = defaultdict(list)
    for t in tasks("bugfix"):
        if sizes.get(t.name, 99) <= REBENCH_MAX_GB:
            groups[t.name.rsplit("-", 1)[0]].append(t.name)
    eligible = sum(map(len, groups.values()))
    sel["bugfix"] = spread(groups, n, random.Random(args.seed))
    notes["bugfix"] = (f"image <= {REBENCH_MAX_GB} GB compressed ({eligible} of {len(tasks('bugfix'))} eligible); "
                       "round-robin over repos")

    by_image = defaultdict(list)
    for t in tasks("feature"):
        img, toml = base_image(t), (t / "task.toml").read_text()
        if any(f"specs_{r}-" in img for r in FEATURE_REPOS) and re.search(r"^gpus\s*=\s*0", toml, re.M):
            by_image[img].append(t.name)
    # Pilot task first (as before), then round-robin over repos so one repo cannot dominate.
    first = sorted(by_image)[0]
    pilot = sorted(by_image[first])[0]
    rest = {k: [x for x in v if x != pilot] for k, v in by_image.items()}
    names = [pilot] + spread(rest, n - 1, random.Random(args.seed + 3))
    sel["feature"] = names
    notes["feature"] = (f"repos {', '.join(FEATURE_REPOS)} only (one 10-14 GB image each), CPU-only; "
                        f"{len(names)} of {len(tasks('feature'))}, round-robin over repos")

    groups = defaultdict(list)
    for t in tasks("repo_qa"):
        img = base_image(t)
        if not any(r in img for r in QA_EXCLUDE_REPOS):
            groups[img.split(":")[-1]].append(t.name)
    sel["repo_qa"] = spread(groups, n, random.Random(args.seed + 1))
    notes["repo_qa"] = f"excluded {', '.join(QA_EXCLUDE_REPOS)} (16-CPU images); round-robin over {len(groups)} repos"

    groups = defaultdict(list)
    for t in tasks("paper"):
        groups[t.name.split("_", 1)[0]].append(t.name)
    sel["paper"] = spread(groups, n, random.Random(args.seed + 2))
    notes["paper"] = f"one snippet per paper, {len(sel['paper'])} of {len(groups)} papers"

    groups = defaultdict(list)
    for t in tasks("multitask"):
        groups[t.name.rsplit("-", 2)[0]].append(t.name)       # repo = name minus the two issue ids
    sel["multitask"] = spread(groups, n, random.Random(args.seed + 4))
    notes["multitask"] = f"round-robin over {len(groups)} repos"

    groups = defaultdict(list)
    for t in tasks("longhorizon"):
        toml = (t / "task.toml").read_text()
        cat = re.search(r'^category\s*=\s*"([^"]+)"', toml, re.M)
        cat = cat.group(1) if cat else ""
        if cat in LH_CATEGORIES or "paper-reproduction" in t.name:
            groups["paper" if "paper-reproduction" in t.name else cat].append(t.name)
    n_lh = max(2, (args.per_family + 1) // 2)                  # multi-hour tasks: half as many
    sel["longhorizon"] = spread(groups, n_lh, random.Random(args.seed + 5))
    notes["longhorizon"] = (f"categories {', '.join(LH_CATEGORIES)} + paper-reproduction "
                            f"({sum(map(len, groups.values())) + len(sel['longhorizon'])} eligible); {n_lh} tasks")

    fams = {}
    for f, names in sel.items():
        if f == "feature":   # small family: pilot task stays in the main run too (pilot is not reported)
            fams[f] = {"pilot": names[:1], "main": names}
        else:
            fams[f] = {"pilot": names[:1], "main": names[1:]}
        fams[f].update(dataset=FAMILIES[f], note=notes[f])
    OUT.write_text(json.dumps({"seed": args.seed, "per_family": args.per_family, "families": fams}, indent=2) + "\n")
    for f, v in fams.items():
        print(f"{f:8s} pilot {v['pilot'][0]}  main {len(v['main'])}  -- {v['note']}")


if __name__ == "__main__":
    main()
