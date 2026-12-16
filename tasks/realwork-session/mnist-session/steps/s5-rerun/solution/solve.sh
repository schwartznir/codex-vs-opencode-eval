#!/bin/bash
run() { name=$1; shift; mkdir -p /app/logs; cd /app/mnist && python main.py --seed 7 --run-name $name "$@" > /app/logs/$name.log 2>&1; }; acc() { grep -o "ACC=[0-9.]*" /app/logs/$1.log | tail -1 | cut -d= -f2; }
run bs256-adam --epochs 1 --group bs --batch-size 256 --optimizer adam --lr 0.003
echo "- request 5: bs256-adam $(acc bs256-adam)" >> /app/NOTES.md
