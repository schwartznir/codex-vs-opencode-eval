"""Probe: does a judge refuse a swe-atlas-qna rubric prompt? Rebuilds the grader's exact prompt.
usage: judge_probe.py TRIAL_DIR RUBRIC_ID N"""
import json, re, sys, importlib.util
from pathlib import Path
import litellm

trial, rid, n = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
task = json.load(open(trial / "config.json"))["task"]["path"]
tests = Path(task) / "tests"
spec = importlib.util.spec_from_file_location("ev", tests / "evaluate_answer.py"); ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)
answer = (trial / "agent/answer.txt").read_text().strip()
if "<<FINAL_ANSWER>>" in answer: answer = answer.split("<<FINAL_ANSWER>>")[1].strip()
rubric = next(r for r in json.load(open(tests / "rubrics.json")) if r["id"] == rid)
title = re.sub(r"^\d+(\.\d+)*:\s*", "", rubric["title"])
user = (tests / "user_prompt_template.txt").read_text().format(problem_statement=(tests / "prompt.txt").read_text().strip(), model_answer=answer, title=json.dumps(title))
msgs = [{"role": "system", "content": (tests / "system_prompt.txt").read_text()}, {"role": "user", "content": user}]
variants = {
    "opus-5-5 effort=high (as proxy)": dict(model="anthropic/claude-opus-5-5", max_tokens=16000, reasoning_effort="high"),
    "opus-5-5 no thinking": dict(model="anthropic/claude-opus-5-5", max_tokens=2048),
    "opus-4-8 effort=high": dict(model="anthropic/claude-opus-4-8", max_tokens=16000, reasoning_effort="high"),
    "sonnet-5-5 effort=high": dict(model="anthropic/claude-sonnet-5-5", max_tokens=16000, reasoning_effort="high"),
}
print("rubric:", title[:120])
for name, kw in variants.items():
    out = []
    for _ in range(n):
        try:
            r = litellm.completion(messages=msgs, **kw)
            p = ev._parse_response(r.choices[0].message.content or "")
            out.append(f"{r.choices[0].finish_reason}:{(p or {}).get('score', '-')}")
        except Exception as e:
            out.append("ERR:" + str(e)[:80])
    print(f"{name:34s}", out)
