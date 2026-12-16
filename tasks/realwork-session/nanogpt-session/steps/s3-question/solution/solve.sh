#!/bin/bash
echo "- request 3: tokens per iteration = gradient_accumulation_steps * ddp_world_size * batch_size * block_size = 1 * 1 * 32 * 128 = 4096 (tokens_per_iter in train.py)" >> /app/NOTES.md
