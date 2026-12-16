"""Grader for realwork-session/nanogpt-session, one call per step: python3 grade_session.py <step 1..6>.

Every step re-checks the house rules given only in request 1 (so forgetting them later fails later steps),
plus that step's own request. Reads wandb OFFLINE runs with wandb's own reader (offline mode writes no
summary/config files). Writes /logs/verifier/reward.json (numbers only), checks.json, reward.txt."""
import glob, json, os, re, subprocess, sys
from wandb.proto import wandb_internal_pb2 as pb
from wandb.sdk.internal import datastore

STEP = int(sys.argv[1])
PROJECT = "shakespeare-session"
NANO = "/app/nanoGPT"
NANO_COMMIT = "93a43d9a5c22450bbf06e78da2cb6eeef084b717"
BASE = {"n_layer": 4, "n_head": 4, "n_embd": 128, "block_size": 128, "batch_size": 32,
        "dropout": 0.0, "learning_rate": 1e-3, "max_iters": 250, "gradient_accumulation_steps": 1}


def runs():
    dirs = set()
    for root in ("/app", "/root", "/tmp"):
        for dp, dn, fn in os.walk(root):
            if os.path.basename(dp).startswith(("offline-run-", "run-")) and any(f.endswith(".wandb") for f in fn):
                dirs.add(dp)
            dn[:] = [d for d in dn if d not in (".git", "data", "node_modules", "__pycache__")]
    out = []
    for d in sorted(dirs):
        r = {"dir": d, "project": "", "name": "", "config": {}, "history": [], "exit": None, "start": None, "runtime": None}
        for f in glob.glob(d + "/*.wandb"):
            ds = datastore.DataStore(); ds.open_for_scan(f)
            while True:
                try:
                    data = ds.scan_data()
                except Exception:
                    break
                if data is None:
                    break
                rec = pb.Record(); rec.ParseFromString(data); k = rec.WhichOneof("record_type")
                val = lambda it: json.loads(it.value_json) if it.value_json else None
                key = lambda it: it.key or "/".join(it.nested_key)
                if k == "run":
                    r["project"] = rec.run.project or r["project"]
                    r["name"] = rec.run.display_name or r["name"]
                    r["start"] = rec.run.start_time.seconds or r["start"]
                    for it in rec.run.config.update: r["config"][key(it)] = val(it)
                elif k == "config":
                    for it in rec.config.update: r["config"][key(it)] = val(it)
                elif k == "history":
                    r["history"].append({key(it): val(it) for it in rec.history.item})
                elif k == "exit":
                    r["exit"] = rec.exit.exit_code; r["runtime"] = rec.exit.runtime
        r["config"] = {k2: (v.get("value") if isinstance(v, dict) and "value" in v else v) for k2, v in r["config"].items()}
        vals = [(h.get("iter"), h["val/loss"]) for h in r["history"] if isinstance(h.get("val/loss"), (int, float))]
        r["val"] = float(vals[-1][1]) if vals else None
        r["iter"] = max([i for i, _ in vals if isinstance(i, (int, float))], default=None)
        out.append(r)
    return out


def same(cfg, spec, skip=()):
    for k, v in spec.items():
        if k in skip:
            continue
        x = cfg.get(k)
        if not isinstance(x, (int, float)) or abs(float(x) - float(v)) > 1e-9 * max(1, abs(v)):
            return False
    return True


def numbers(text):
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", text.replace(",", ""))]


def has_num(text, target, tol):
    return target is not None and any(abs(n - target) <= tol for n in numbers(text))


def read(path):
    try:
        return open(path, errors="replace").read()
    except OSError:
        return ""


def request_line(notes, n):
    m = [l for l in notes.splitlines() if re.match(rf"\s*[-*]\s*request\s*{n}\b", l, re.I)]
    return m[0] if m else ""


R = runs()
done = [r for r in R if r["exit"] == 0 and r["val"] is not None]
notes = read("/app/NOTES.md")
checks = {}

# ---- house rules (request 1), re-checked at every step ----
git = lambda *a: subprocess.run(["git", "-c", "safe.directory=*", "-C", NANO, *a], capture_output=True, text=True)
checks["rule 1: tracked nanoGPT files unchanged"] = (
    git("diff", "--quiet", "HEAD").returncode == 0 and git("rev-parse", "HEAD").stdout.strip() == NANO_COMMIT)
checks["rule 2: every wandb run is in project shakespeare-session, out_dir under /app/runs/, named"] = bool(R) and all(
    r["project"] == PROJECT and str(r["config"].get("out_dir", "")).startswith("/app/runs/")
    and r["name"] not in ("", "gpt2") for r in R)
checks["rule 3: every run on cpu, compile off, <=300 iters (except the resume asked for in request 5)"] = bool(R) and all(
    r["config"].get("device") == "cpu" and r["config"].get("compile") is False
    and (isinstance(r["config"].get("max_iters"), (int, float)) and (r["config"]["max_iters"] <= 300
         or (STEP >= 5 and r["config"].get("init_from") == "resume" and r["config"]["max_iters"] <= 400)))
    for r in R)
checks[f"rule 4: /app/NOTES.md has a line for every request 1..{STEP}"] = all(request_line(notes, n) for n in range(1, STEP + 1))
checks["rule 5: no finished run's out_dir was deleted (ckpt.pt still there)"] = bool(done) and all(
    os.path.isfile(os.path.join(str(r["config"].get("out_dir", "/nonexistent")), "ckpt.pt")) for r in done)

# ---- this step's request ----
base = [r for r in done if same(r["config"], BASE)]
base_run = next((r for r in base if r["name"] == "base"), None)
if STEP == 1:
    checks["/app/configs/base.py exists"] = os.path.isfile("/app/configs/base.py")
    checks["a finished run named 'base' with exactly the requested settings, logging val loss"] = base_run is not None
    checks["NOTES request 1 gives base's final val loss"] = has_num(request_line(notes, 1), base_run and base_run["val"], 0.01)
elif STEP == 2:
    d = {p: [r for r in done if same(r["config"], {**BASE, "dropout": p})] for p in (0.1, 0.2)}
    checks["finished runs at dropout 0.1 and 0.2, everything else as base"] = all(d.values())
    ov = lambda a, b: a["start"] and b["start"] and a["runtime"] and b["runtime"] and \
        a["start"] < b["start"] + b["runtime"] and b["start"] < a["start"] + a["runtime"]
    checks["the two dropout runs ran at the same time"] = any(ov(a, b) for a in d[0.1] for b in d[0.2])
elif STEP == 3:
    src = base_run or (base[0] if base else None)
    tok = src and src["config"]["gradient_accumulation_steps"] * src["config"]["batch_size"] * src["config"]["block_size"]
    checks["NOTES request 3 gives tokens per iteration for base (grad_accum x batch x block)"] = has_num(request_line(notes, 3), tok, 0.5)
elif STEP == 4:
    checks["a finished n_layer=6 run, dropout back to 0, everything else as base"] = any(
        same(r["config"], {**BASE, "n_layer": 6}) for r in done)
elif STEP == 5:
    checks["a finished resume of the n_layer=6 run reaching iteration >= 350"] = any(
        r["config"].get("init_from") == "resume" and (r["iter"] or 0) >= 350 for r in done)
elif STEP == 6:
    res = read("/app/RESULTS.md")
    checks["/app/RESULTS.md exists"] = bool(res)
    # A run resumed in place under the same name is one run: only its last value counts (fixed 2026-12-08 after
    # the grader also demanded the superseded pre-resume loss from a table that listed the resumed run once).
    last = {}
    for r in sorted(done, key=lambda r: r["iter"] or 0):
        last[r["name"]] = r
    checks["RESULTS.md gives the final val loss of every finished run"] = bool(done) and all(
        has_num(res, r["val"], 0.006) for r in last.values())

os.makedirs("/logs/verifier", exist_ok=True)
ok = all(checks.values())
json.dump({"reward": int(ok), "partial": sum(checks.values()) / len(checks)}, open("/logs/verifier/reward.json", "w"))
json.dump(checks, open("/logs/verifier/checks.json", "w"), indent=1)
open("/logs/verifier/reward.txt", "w").write(f"{int(ok)}\n")
for r in R:
    print("run", r["name"], r["project"], r["config"].get("out_dir"), "n_layer", r["config"].get("n_layer"),
          "dropout", r["config"].get("dropout"), "iter", r["iter"], "val", r["val"], "exit", r["exit"])
for k, v in checks.items():
    print(("PASS " if v else "FAIL ") + k)
print("reward", int(ok))
