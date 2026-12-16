"""Which fallback judge agrees with the primary judge (Claude Opus 5.5)? For every rubric Opus 5.5
graded in the given repo Q&A jobs, grade it once more with each candidate, using the grader's own
prompt, parser and scoring, and count agreement. Also compares candidates on the refused rubrics.
usage: judge_agreement.py JOB_DIR...   (needs ANTHROPIC_API_KEY)"""
import importlib.util, json, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import litellm

CANDIDATES = {"claude-sonnet-5-5": (2, 10), "claude-opus-4-8": (5, 25)}   # $ per M tokens in/out


def items():
    for job in sys.argv[1:]:
        for t in sorted(Path(job).glob("*/")):
            rg = t / "verifier/regraded.json"
            if not rg.exists():
                continue
            tests = Path(json.load(open(t / "config.json"))["task"]["path"]) / "tests"
            spec = importlib.util.spec_from_file_location("ev", tests / "evaluate_answer.py")
            ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)
            answer = (t / "agent/answer.txt").read_text().strip()
            if "<<FINAL_ANSWER>>" in answer:
                parts = answer.split("<<FINAL_ANSWER>>"); answer = parts[1].strip() if len(parts) >= 2 else answer
            rubrics = {r["id"]: r for r in json.load(open(tests / "rubrics.json"))}
            system = (tests / "system_prompt.txt").read_text()
            template = (tests / "user_prompt_template.txt").read_text()
            problem = (tests / "prompt.txt").read_text().strip()
            for r in json.load(open(rg))["rubric_scores"]:
                rub = rubrics[r["id"]]
                title = re.sub(r"^\d+(\.\d+)*:\s*", "", rub["title"])
                msgs = [{"role": "system", "content": system},
                        {"role": "user", "content": template.format(problem_statement=problem, model_answer=answer, title=json.dumps(title))}]
                yield dict(trial=t.name, rid=r["id"], judge=r["judge"], ref=(r["score"] or {}).get("score"),
                           msgs=msgs, rtype=str(rub.get("annotations", {}).get("type", "")), ev=ev)


def grade(it, model):
    for _ in range(4):
        try:
            out = litellm.completion(model="anthropic/" + model, messages=it["msgs"], max_tokens=16000, reasoning_effort="high")
        except Exception as e:
            continue
        u = out.usage
        p = it["ev"]._parse_response(out.choices[0].message.content or "")
        c = it["ev"]._canonicalize_judge_result(p, it["rtype"]) if p else None
        if c and c["score"] in {"0", "1"}:
            return c["score"], u.prompt_tokens, u.completion_tokens
    return None, 0, 0


its = list(items())
res = {}
with ThreadPoolExecutor(6) as pool:
    for m in CANDIDATES:
        res[m] = list(pool.map(lambda it: grade(it, m), its))
prim = [i for i, it in enumerate(its) if it["judge"] == "claude-opus-5-5"]
refused = [i for i, it in enumerate(its) if it["judge"] != "claude-opus-5-5"]
for m, (pin, pout) in CANDIDATES.items():
    agree = sum(res[m][i][0] == its[i]["ref"] for i in prim)
    tin = sum(x[1] for x in res[m]); tout = sum(x[2] for x in res[m])
    print(f"{m:18s} agrees with Opus 5.5 on {agree}/{len(prim)} rubrics; "
          f"cost ${(tin*pin + tout*pout)/1e6:.2f} for {len(its)} gradings ({tin/1e3:.0f}k in, {tout/1e3:.0f}k out)")
    for i in prim:
        if res[m][i][0] != its[i]["ref"]:
            print(f"    disagree: {its[i]['trial']} {its[i]['rid'][:8]} opus5.5={its[i]['ref']} {m}={res[m][i][0]}")
a, b = CANDIDATES
print(f"refused-by-Opus-5.5 rubrics: Sonnet 5.5 and Opus 4.8 agree on "
      f"{sum(res[a][i][0] == res[b][i][0] for i in refused)}/{len(refused)}")
