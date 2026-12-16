#!/bin/bash
mkdir -p /logs/verifier
python3 /tests/grade.py 2>&1 | tail -20
[ -f /logs/verifier/reward.txt ] || echo 0 > /logs/verifier/reward.txt
