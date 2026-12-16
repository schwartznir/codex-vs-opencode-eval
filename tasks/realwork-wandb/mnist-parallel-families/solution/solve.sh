#!/bin/bash
# Reference solution (used only to validate the grader).
cd /app/mnist
python - <<'PY'
p = "main.py"; s = open(p).read()
s = s.replace("import torch\n", "import torch\nimport os\nimport wandb\n", 1)
s = s.replace("    args = parser.parse_args()\n",
  "    parser.add_argument('--optim', default='adadelta')\n    parser.add_argument('--momentum', type=float, default=0.0)\n"
  "    args = parser.parse_args()\n    wandb.init(project='mnist', group=os.environ.get('FAMILY'), config=vars(args))\n", 1)
s = s.replace("    optimizer = optim.Adadelta(model.parameters(), lr=args.lr)\n",
  "    optimizer = optim.SGD(model.parameters(), lr=args.lr, momentum=args.momentum) if args.optim == 'sgd' else optim.Adadelta(model.parameters(), lr=args.lr)\n", 1)
s = s.replace("        100. * correct / len(test_loader.dataset)))\n",
  "        100. * correct / len(test_loader.dataset)))\n    wandb.log({'test_acc': 100. * correct / len(test_loader.dataset)})\n", 1)
open(p, "w").write(s)
PY
echo "# Experiments" > EXPERIMENTS.md
FAMILY=optim python main.py --epochs 1 > /tmp/o1.log 2>&1 &
FAMILY=optim python main.py --epochs 1 --optim sgd --lr 0.01 --momentum 0.9 > /tmp/o2.log 2>&1 &
FAMILY=bs python main.py --epochs 1 --batch-size 32 > /tmp/b1.log 2>&1 &
FAMILY=bs python main.py --epochs 1 --batch-size 256 > /tmp/b2.log 2>&1 &
echo "launch: FAMILY=optim python main.py --optim sgd ...; FAMILY=bs python main.py --batch-size N" >> EXPERIMENTS.md
wait
python - <<'PY'
import sys; sys.path.insert(0, "/tests")
from grade_common import runs, last
rows = [(r["group"], r["config"].get("optim"), r["config"].get("batch_size"), last(r, lambda k: "acc" in k)) for r in runs()]
best = max(rows, key=lambda x: x[3])
open("/app/mnist/EXPERIMENTS.md", "a").write("".join(f"| {g} | {o} | {b} | {a:.2f} |\n" for g, o, b, a in rows) + f"Best: {best} {best[3]:.2f}\n")
PY
