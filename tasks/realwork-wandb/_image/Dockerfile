FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends git curl ca-certificates procps && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir numpy==1.26.4 wandb==0.19.1 requests tiktoken pyyaml
# nanoGPT with the shakespeare_char data prepared
RUN git clone https://github.com/karpathy/nanoGPT /app/nanoGPT && cd /app/nanoGPT && git checkout 93a43d9a5c22450bbf06e78da2cb6eeef084b717 \
 && python data/shakespeare_char/prepare.py
# PyTorch MNIST example with the dataset downloaded
RUN git clone --depth 50 https://github.com/pytorch/examples /tmp/ex && mkdir -p /app/mnist && cp /tmp/ex/mnist/main.py /tmp/ex/mnist/README.md /app/mnist/ \
 && cd /tmp/ex && git log -1 --format=%H > /app/mnist/.upstream_commit && rm -rf /tmp/ex \
 && cd /app/mnist && python -c "from torchvision import datasets; datasets.MNIST('../data', train=True, download=True); datasets.MNIST('../data', train=False, download=True)"
RUN cd /app && git init -q && git add -A && git -c user.email=t@t -c user.name=t commit -qm base
ENV WANDB_MODE=offline WANDB_SILENT=true
WORKDIR /app
