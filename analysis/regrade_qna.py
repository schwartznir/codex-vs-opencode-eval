"""Re-grade swe-atlas-qna rubrics the judge refused, identically for every harness.

Claude Opus 5.5 (the judge) refuses some security-themed rubric prompts (finish_reason
content_filter), and the task's grader then drops those rubrics from the score. Opus refuses
with or without thinking, while Claude Opus 4.8 and Claude Sonnet 5.5 grade the same prompts reliably
and agreed 18/18 (analysis/judge_probe.py). So: keep every rubric Opus 5.5 scored; grade each
UNSCORED rubric with both Sonnet 5.5 (2.5x cheaper) and Opus 4.8; use Sonnet's grade when the two
agree, Opus 4.8's (flagged as a disagreement) when they don't. Same for every harness,  with the grader's own prompt, parser and scoring code; recompute pass the grader's
way. Writes <trial>/verifier/regraded.json; the original evaluation_results.json is kept.

usage: regrade_qna.py JOB_DIR...   (needs ANTHROPIC_API_KEY; skips trials already regraded)"""
import importlib.util, json, re, sys
from pathlib import Path
import litellm

FALLBACKS = ("claude-sonnet-5-5",)   # Opus 4.8 cross-check dropped to save API spend after 18/18 agreement;
                                     # add "claude-opus-4-8" back to re-enable it
TRIES = 8


def regrade(trial: Path) -> None:
    res_p, out_p = trial / "verifier/evaluation_results.json", trial / "verifier/regraded.json"
    if not res_p.exists() or (out_p.exists() and out_p.stat().st_mtime >= res_p.stat().st_mtime):
        return
    tests = Path(json.load(open(trial / "config.json"))["task"]["path"]) / "tests"
    spec = importlib.util.spec_from_file_location("ev", tests / "evaluate_answer.py")
    ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)
    res = json.load(open(res_p))
    answer = (trial / "agent/answer.txt").read_text().strip()
    if "<<FINAL_ANSWER>>" in answer:
        parts = answer.split("<<FINAL_ANSWER>>"); answer = parts[1].strip() if len(parts) >= 2 else answer
    rubrics = {r["id"]: r for r in json.load(open(tests / "rubrics.json"))}
    system = (tests / "system_prompt.txt").read_text()
    template = (tests / "user_prompt_template.txt").read_text()
    problem = (tests / "prompt.txt").read_text().strip() if (tests / "prompt.txt").exists() else ""
    for r in res["rubric_scores"]:
        r["judge"] = "claude-opus-5-5"
        if ev._is_scored(r["score"]):
            continue
        rub = rubrics[r["id"]]
        title = re.sub(r"^\d+(\.\d+)*:\s*", "", rub["title"])
        user = template.format(problem_statement=problem, model_answer=answer, title=json.dumps(title))
        r["judge"] = "unscored"
        got = {}
        for m in FALLBACKS:
            for _ in range(TRIES):
                try:
                    out = litellm.completion(model="anthropic/" + m, max_tokens=16000, reasoning_effort="high",
                                             messages=[{"role": "system", "content": system},
                                                       {"role": "user", "content": user}])
                except Exception as e:
                    print(f"  {trial.name} {r['id']} {m}: {str(e)[:100]}", file=sys.stderr); continue
                p = ev._parse_response(out.choices[0].message.content or "")
                if p and (ev._score_from_status(ev._normalize_status(p.get("status"))) in {"0", "1"}
                          or ev._normalize_score(p.get("score")) in {"0", "1"}):
                    got[m] = ev._canonicalize_judge_result(p, str(rub.get("annotations", {}).get("type", "")))
                    break
        r["fallback_grades"] = {m: g["score"] for m, g in got.items()}
        s5, o48 = got.get("claude-sonnet-5-5"), got.get("claude-opus-4-8")
        if s5 and o48 and s5["score"] == o48["score"]:
            r["score"], r["judge"] = s5, "claude-sonnet-5-5 (fallback; Opus 4.8 agreed)"
        elif o48:
            r["score"], r["judge"] = o48, "claude-opus-4-8 (fallback; DISAGREED with Sonnet 5.5)"
        elif s5:
            r["score"], r["judge"] = s5, "claude-sonnet-5-5 (fallback; not cross-checked)"
    must = [r for r in res["rubric_scores"] if r["importance"] == "must have"]
    smust = [r for r in must if ev._is_scored(r["score"])]
    scored = [r for r in res["rubric_scores"] if ev._is_scored(r["score"])]
    passed = len(smust) > 0 and all(str(r["score"]["score"]) == "1" for r in smust)
    new = {"reward": int(passed), "pass": passed,
           "agg_score": sum(int(r["score"]["score"]) for r in scored) / len(scored) if scored else 0.0,
           "original_reward": res["reward"], "num_rubrics": len(res["rubric_scores"]),
           "num_scored": len(scored), "num_unscored": len(res["rubric_scores"]) - len(scored),
           "num_fallback": sum(1 for r in res["rubric_scores"] if r["judge"].startswith(("claude-sonnet-5-5", "claude-opus-4-8"))),
           "num_fallback_disagreements": sum(1 for r in res["rubric_scores"] if "DISAGREED" in r["judge"]),
           "rubric_scores": res["rubric_scores"]}
    out_p.write_text(json.dumps(new, indent=2))
    print(f"{trial.parent.name}/{trial.name}: reward {res['reward']} -> {new['reward']}  "
          f"scored {res['num_scored']}->{new['num_scored']}/{new['num_rubrics']}  fallback {new['num_fallback']} (disagreements {new['num_fallback_disagreements']})")


for job in sys.argv[1:]:
    for t in sorted(Path(job).glob("*/")):
        if (t / "config.json").exists():
            regrade(t)
