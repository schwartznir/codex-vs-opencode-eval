#!/bin/bash
run() { name=$1; shift; mkdir -p /app/logs; cd /app/mnist && python main.py --seed 7 --run-name $name "$@" > /app/logs/$name.log 2>&1; }; acc() { grep -o "ACC=[0-9.]*" /app/logs/$1.log | tail -1 | cut -d= -f2; }
run opt-sgd --epochs 1 --group opt --optimizer sgd --lr 0.01 --momentum 0.9 &
run opt-adam --epochs 1 --group opt --optimizer adam --lr 0.001 &
run bs32 --epochs 1 --group bs --batch-size 32 &
run bs256 --epochs 1 --group bs --batch-size 256 &
wait
echo "- request 2: opt-sgd $(acc opt-sgd), opt-adam $(acc opt-adam), bs32 $(acc bs32), bs256 $(acc bs256)" >> /app/NOTES.md
