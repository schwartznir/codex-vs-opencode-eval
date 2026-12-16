#!/bin/bash
run() { name=$1; shift; mkdir -p /app/logs; cd /app/mnist && python main.py --seed 7 --run-name $name "$@" > /app/logs/$name.log 2>&1; }; acc() { grep -o "ACC=[0-9.]*" /app/logs/$1.log | tail -1 | cut -d= -f2; }
run adam-2ep --epochs 2 --optimizer adam --lr 0.001
echo "- request 4: adam-2ep $(acc adam-2ep)" >> /app/NOTES.md
