Request 2: add an --optimizer flag to main.py (adadelta stays the default; also sgd, which should use --momentum, and adam). Then launch two experiment families at the same time, each in its own wandb group, 1 epoch per run:
- group `opt`: sgd with lr 0.01 and momentum 0.9, and adam with lr 0.001;
- group `bs`: the default setup with batch size 32 and with batch size 256.
