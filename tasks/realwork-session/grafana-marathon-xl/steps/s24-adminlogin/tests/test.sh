#!/bin/bash
mkdir -p /logs/verifier
python3 /tests/grade_marathon.py 24 2>&1 | tail -40
[ -f /logs/verifier/reward.txt ] || echo 0 > /logs/verifier/reward.txt
