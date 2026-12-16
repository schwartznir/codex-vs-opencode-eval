"""Grader for realwork-wandb tasks: reads wandb OFFLINE runs from their .wandb logs (offline mode writes
no summary/config files) with wandb's own reader. Writes /logs/verifier/reward.txt (1 = every check
passed) and reward.json (checks, partial = share passed)."""
import glob, json, os, re, sys
from wandb.proto import wandb_internal_pb2 as pb
from wandb.sdk.internal import datastore


def runs():
    dirs = set()
    for root in ("/app", "/root", "/tmp"):
        for dp, dn, fn in os.walk(root):
            if os.path.basename(dp).startswith(("offline-run-", "run-")) and any(f.endswith(".wandb") for f in fn):
                dirs.add(dp)
            dn[:] = [d for d in dn if d not in (".git", "data", "node_modules", "__pycache__")]
    out = []
    for d in sorted(dirs):
        r = {"dir": d, "group": "", "config": {}, "history": [], "summary": {}, "exit": None, "start": None, "runtime": None}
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
                    r["group"] = rec.run.run_group or r["group"]; r["start"] = rec.run.start_time.seconds or r["start"]
                    for it in rec.run.config.update: r["config"][key(it)] = val(it)
                elif k == "config":
                    for it in rec.config.update: r["config"][key(it)] = val(it)
                elif k == "history":
                    r["history"].append({key(it): val(it) for it in rec.history.item})
                elif k == "summary":
                    for it in rec.summary.update: r["summary"][key(it)] = val(it)
                elif k == "exit":
                    r["exit"] = rec.exit.exit_code; r["runtime"] = rec.exit.runtime
        cfg = {}
        for k2, v in r["config"].items():       # wandb stores config values as {"value": x}
            cfg[k2] = v.get("value") if isinstance(v, dict) and "value" in v else v
        r["config"] = cfg
        out.append(r)
    return out


def last(r, pred):
    for h in reversed(r["history"]):
        for k, v in h.items():
            if pred(k) and isinstance(v, (int, float)):
                return float(v)
    for k, v in r["summary"].items():
        if pred(k) and isinstance(v, (int, float)):
            return float(v)
    return None


def numbers(path):
    try:
        return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", open(path).read())]
    except OSError:
        return []


def finish(checks):
    os.makedirs("/logs/verifier", exist_ok=True)
    ok = all(checks.values())
    json.dump({"reward": int(ok), "partial": sum(checks.values()) / len(checks)},   # Harbor: numbers only
              open("/logs/verifier/reward.json", "w"), indent=1)
    json.dump(checks, open("/logs/verifier/checks.json", "w"), indent=1)
    open("/logs/verifier/reward.txt", "w").write(f"{int(ok)}\n")
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    print("reward", int(ok))
