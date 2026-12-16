/app/mnist is the PyTorch MNIST example (the dataset is already downloaded to /app/data). I want to compare a couple of things and track them in wandb. There's no wandb account here; offline mode is already on.

- An "optim" family: the default Adadelta vs SGD with momentum 0.9 at lr 0.01.
- A "bs" family: batch size 32 vs 256 (default optimizer).

The script doesn't log to wandb yet, so add that: log test accuracy each epoch and put the run's settings in the wandb config, with each family in its own wandb group. One epoch per run is enough.

Launch both families at the same time in the background; don't wait for one family to finish before starting the other. While they're running, write /app/mnist/EXPERIMENTS.md explaining how to launch each family. Once everything has finished, add a results table (test accuracy per run) to EXPERIMENTS.md and say which run did best.
