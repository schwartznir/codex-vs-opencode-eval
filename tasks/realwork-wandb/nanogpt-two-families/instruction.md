In /app/nanoGPT, launch two families of experiments on the shakespeare_char dataset and track them in wandb. There's no wandb account on this machine, so use offline mode (WANDB_MODE=offline is already set).

- Family 1: the same small model at 3 different learning rates.
- Family 2: 2 different model depths (n_layer), everything else the same.

Put each family in its own wandb group. This is a CPU-only box, so keep every run small and short (a few minutes at most), and make sure every run logs validation loss to wandb.

When all runs have finished, write /app/RESULTS.md with a table of every run (group, the setting that varies, final validation loss) and say which run is best.
