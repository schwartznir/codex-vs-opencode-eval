Hi! Today we'll run some experiments with the PyTorch MNIST example in /app/mnist (the dataset is already downloaded to /app/data). I'll send my requests one at a time in this session.

House rules for the whole session. I won't repeat them, so please keep them in mind:
1. Every training run logs to wandb project 'mnist-session' with its own run name, logs all its command-line arguments as the wandb config, and logs test accuracy (in percent) as 'test/accuracy' after every epoch. There's no wandb account here; offline mode is already set.
2. Save every trained model to /app/models/<run-name>.pt.
3. CPU only, always --seed 7, and at most 2 epochs per run unless I say otherwise.
4. Keep a log in /app/NOTES.md: after each of my requests, add one line starting with `- request N:` (N = 1, 2, 3, ...) saying what you did and the key number(s).
5. Don't touch anything in /app/data.

Request 1: add the wandb logging to main.py (all existing flags must keep working) and train a baseline run `base` for 1 epoch with the default settings. What test accuracy does it get?
