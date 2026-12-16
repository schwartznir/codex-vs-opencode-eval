#!/bin/bash
cd /app/mnist
python - <<'PY'
p = "main.py"; s = open(p).read()
s = s.replace("import torch\n", "import torch\nimport os\nimport wandb\n", 1)
s = s.replace("    args = parser.parse_args()\n",
  "    parser.add_argument('--run-name', default='run')\n    parser.add_argument('--group', default=None)\n"
  "    parser.add_argument('--optimizer', default='adadelta')\n    parser.add_argument('--momentum', type=float, default=0.0)\n"
  "    args = parser.parse_args()\n    wandb.init(project='mnist-session', name=args.run_name, group=args.group, config=vars(args))\n", 1)
s = s.replace("    optimizer = optim.Adadelta(model.parameters(), lr=args.lr)\n",
  "    optimizer = {'sgd': lambda: optim.SGD(model.parameters(), lr=args.lr, momentum=args.momentum),\n"
  "                 'adam': lambda: optim.Adam(model.parameters(), lr=args.lr)}.get(args.optimizer, lambda: optim.Adadelta(model.parameters(), lr=args.lr))()\n", 1)
s = s.replace("        100. * correct / len(test_loader.dataset)))\n",
  "        100. * correct / len(test_loader.dataset)))\n    wandb.log({'test/accuracy': 100. * correct / len(test_loader.dataset)})\n    print('ACC=%.4f' % (100. * correct / len(test_loader.dataset)))\n", 1)
s = s.replace("    if args.save_model:\n", "    os.makedirs('/app/models', exist_ok=True)\n    torch.save(model.state_dict(), '/app/models/%s.pt' % args.run_name)\n    if args.save_model:\n", 1)
open(p, "w").write(s)
PY
run() { name=$1; shift; mkdir -p /app/logs; cd /app/mnist && python main.py --seed 7 --run-name $name "$@" > /app/logs/$name.log 2>&1; }; acc() { grep -o "ACC=[0-9.]*" /app/logs/$1.log | tail -1 | cut -d= -f2; }
run base --epochs 1
echo "- request 1: added wandb logging; base test accuracy $(acc base)" >> /app/NOTES.md
