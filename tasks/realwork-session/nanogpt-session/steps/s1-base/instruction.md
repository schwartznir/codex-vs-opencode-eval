Hi! We'll do a few rounds of work on nanoGPT today (/app/nanoGPT; the char-level Shakespeare data in data/shakespeare_char is already prepared). I'll send my requests one at a time in this session.

House rules for the whole session. I won't repeat them, so please keep them in mind:
1. Don't edit any file tracked in /app/nanoGPT (train.py, model.py, configurator.py, the existing configs, ...). Put new config files in /app/configs/ and use command-line overrides if needed.
2. Every training run gets its own out_dir, /app/runs/<run-name>/, and logs to wandb with wandb_project='shakespeare-session' and wandb_run_name='<run-name>'. There's no wandb account here; offline mode is already set.
3. This is a CPU-only box: device=cpu, compile=False, and at most 300 iterations per run unless I say otherwise.
4. Keep a log in /app/NOTES.md: after each of my requests, add one line starting with `- request N:` (N = 1, 2, 3, ...) saying what you did and the key number(s).
5. Never delete anything under /app/runs/.

Request 1: create /app/configs/base.py for a small model (n_layer=4, n_head=4, n_embd=128, block_size=128, batch_size=32, gradient_accumulation_steps=1, dropout=0.0, learning_rate=1e-3, max_iters=250, lr_decay_iters=250, eval_interval=50, eval_iters=20) and train it as run `base`. What's its final validation loss?
