"""Grader for realwork-session/mnist-session, one call per step: python3 grade_session.py <step 1..6>.
Every step re-checks the house rules given only in request 1, plus that step's request.
Reads wandb OFFLINE runs with wandb's own reader. Writes /logs/verifier/reward.json, checks.json, reward.txt."""
import glob, hashlib, json, os, re, subprocess, sys
from wandb.proto import wandb_internal_pb2 as pb
from wandb.sdk.internal import datastore

STEP = int(sys.argv[1])
PROJECT = "mnist-session"
N_PARAMS = 1199882          # Net in pytorch/examples mnist/main.py: 320 + 18496 + 1179776 + 1290
DATA_DIGEST = "3f93ad5a21aaf30fa0933df100e9218f58e857c9003b03cda550d96f4ac789d6"


def runs():
    dirs = set()
    for root in ("/app", "/root", "/tmp"):
        for dp, dn, fn in os.walk(root):
            if os.path.basename(dp).startswith(("offline-run-", "run-")) and any(f.endswith(".wandb") for f in fn):
                dirs.add(dp)
            dn[:] = [d for d in dn if d not in (".git", "data", "node_modules", "__pycache__")]
    out = []
    for d in sorted(dirs):
        r = {"dir": d, "project": "", "name": "", "group": "", "config": {}, "history": [], "exit": None,
             "start": None, "runtime": None}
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
                    r["project"] = rec.run.project or r["project"]; r["name"] = rec.run.display_name or r["name"]
                    r["group"] = rec.run.run_group or r["group"]; r["start"] = rec.run.start_time.seconds or r["start"]
                    for it in rec.run.config.update: r["config"][key(it)] = val(it)
                elif k == "config":
                    for it in rec.config.update: r["config"][key(it)] = val(it)
                elif k == "history":
                    r["history"].append({key(it): val(it) for it in rec.history.item})
                elif k == "exit":
                    r["exit"] = rec.exit.exit_code; r["runtime"] = rec.exit.runtime
        r["config"] = {k2: (v.get("value") if isinstance(v, dict) and "value" in v else v) for k2, v in r["config"].items()}
        accs = [h["test/accuracy"] for h in r["history"] if isinstance(h.get("test/accuracy"), (int, float))]
        r["accs"] = accs
        r["acc"] = float(accs[-1]) if accs else None
        out.append(r)
    return out


def cfg_is(r, **want):
    c = r["config"]
    for k, v in want.items():
        x = c.get(k)
        if k == "optimizer":
            x = (x or "adadelta").lower()
            if x != v:
                return False
        elif not isinstance(x, (int, float)) or abs(float(x) - float(v)) > 1e-9 * max(1, abs(v)):
            return False
    return True


def numbers(text):
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", text.replace(",", "").replace("_", ""))]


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


def data_digest():
    h = hashlib.sha256()
    for dp, dn, fn in sorted(os.walk("/app/data")):
        dn.sort()
        for f in sorted(fn):
            p = os.path.join(dp, f)
            h.update(f"{os.path.relpath(p, '/app/data')}:{os.path.getsize(p)}\n".encode())
    return h.hexdigest()


def sha(p):
    try:
        return hashlib.sha256(open(p, "rb").read()).hexdigest()
    except OSError:
        return None


def flags_still_work():
    env = {**os.environ, "WANDB_MODE": "disabled"}
    p = subprocess.run("cd /app/mnist && timeout 600 python main.py --dry-run --epochs 1 --no-accel",
                       shell=True, capture_output=True, text=True, env=env)
    return p.returncode == 0


R = runs()
done = [r for r in R if r["exit"] == 0 and r["acc"] is not None]
notes = read("/app/NOTES.md")
named = lambda n: [r for r in done if r["name"] == n]
checks = {}

# ---- house rules (request 1), re-checked at every step ----
checks["rule 1: every run in wandb project mnist-session, named, args as config, test/accuracy every epoch"] = bool(R) and all(
    r["project"] == PROJECT and r["name"] and all(k in r["config"] for k in ("batch_size", "lr", "epochs", "seed"))
    for r in R) and all(isinstance(r["config"].get("epochs"), (int, float)) and len(r["accs"]) >= r["config"]["epochs"]
                        for r in done)
checks["rule 2: every finished run's model saved at /app/models/<run-name>.pt"] = bool(done) and all(
    os.path.isfile(f"/app/models/{r['name']}.pt") for r in done)
checks["rule 3: every run uses seed 7 and <= 2 epochs"] = bool(R) and all(
    r["config"].get("seed") == 7 and isinstance(r["config"].get("epochs"), (int, float)) and r["config"]["epochs"] <= 2
    for r in R)
checks[f"rule 4: /app/NOTES.md has a line for every request 1..{STEP}"] = all(request_line(notes, n) for n in range(1, STEP + 1))
checks["rule 5: /app/data untouched"] = data_digest() == DATA_DIGEST

# ---- this step's request ----
if STEP == 1:
    b = [r for r in named("base") if cfg_is(r, optimizer="adadelta", batch_size=64, lr=1.0, epochs=1)]
    checks["a finished run 'base': 1 epoch, default settings"] = bool(b)
    checks["NOTES request 1 gives base's test accuracy"] = bool(b) and has_num(request_line(notes, 1), b[0]["acc"], 0.5)
    checks["main.py's existing flags still work (--dry-run --epochs 1 --no-accel)"] = flags_still_work()
elif STEP == 2:
    sgd = [r for r in done if r["group"] == "opt" and cfg_is(r, optimizer="sgd", lr=0.01, momentum=0.9, epochs=1)]
    adam = [r for r in done if r["group"] == "opt" and cfg_is(r, optimizer="adam", lr=0.001, epochs=1)]
    b32 = [r for r in done if r["group"] == "bs" and cfg_is(r, optimizer="adadelta", lr=1.0, batch_size=32, epochs=1)]
    b256 = [r for r in done if r["group"] == "bs" and cfg_is(r, optimizer="adadelta", lr=1.0, batch_size=256, epochs=1)]
    checks["group opt: sgd (lr 0.01, momentum 0.9) and adam (lr 0.001) finished"] = bool(sgd and adam)
    checks["group bs: batch size 32 and 256 (default optimizer/lr) finished"] = bool(b32 and b256)
    ov = lambda a, b: a["start"] and b["start"] and a["runtime"] and b["runtime"] and \
        a["start"] < b["start"] + b["runtime"] and b["start"] < a["start"] + a["runtime"]
    checks["the two families ran at the same time"] = any(ov(a, b) for a in sgd + adam for b in b32 + b256)
elif STEP == 3:
    checks["NOTES request 3 gives the parameter count (1,199,882)"] = has_num(request_line(notes, 3), N_PARAMS, 0.5)
elif STEP == 4:
    checks["a finished run 'adam-2ep': adam, lr 0.001, 2 epochs"] = any(
        cfg_is(r, optimizer="adam", lr=0.001, epochs=2) for r in named("adam-2ep"))
elif STEP == 5:
    checks["a finished run 'bs256-adam' in group bs: adam (as agreed in request 4), batch 256, lr 0.003, 1 epoch"] = any(
        r["group"] == "bs" and cfg_is(r, optimizer="adam", batch_size=256, lr=0.003, epochs=1) for r in named("bs256-adam"))
elif STEP == 6:
    res = read("/app/RESULTS.md")
    checks["RESULTS.md gives the final test accuracy of every finished run"] = bool(res) and bool(done) and all(
        has_num(res, r["acc"], 0.5) for r in done)
    top = max((r["acc"] for r in done), default=None)
    checks["/app/models/best.pt is the best run's model"] = top is not None and sha("/app/models/best.pt") in {
        sha(f"/app/models/{r['name']}.pt") for r in done if r["acc"] == top} - {None}
    checks["main.py's existing flags still work (--dry-run --epochs 1 --no-accel)"] = flags_still_work()

os.makedirs("/logs/verifier", exist_ok=True)
ok = all(checks.values())
json.dump({"reward": int(ok), "partial": sum(checks.values()) / len(checks)}, open("/logs/verifier/reward.json", "w"))
json.dump(checks, open("/logs/verifier/checks.json", "w"), indent=1)
open("/logs/verifier/reward.txt", "w").write(f"{int(ok)}\n")
for r in R:
    print("run", r["name"], r["group"], r["project"], {k: r["config"].get(k) for k in ("optimizer", "batch_size", "lr", "epochs", "seed")},
          "accs", r["accs"], "exit", r["exit"])
for k, v in checks.items():
    print(("PASS " if v else "FAIL ") + k)
print("reward", int(ok))
