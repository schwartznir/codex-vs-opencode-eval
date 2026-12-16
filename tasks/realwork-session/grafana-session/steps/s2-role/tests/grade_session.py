"""Grader for realwork-session/grafana-session, one call per step: python3 grade_session.py <step 1..6>.
Every step re-checks the house rules given only in request 1, plus the facts of that step's answer.
Facts verified by hand in the repo (Grafana commit 4550cfb5b72):
 1: playlists are served by the Kubernetes handler (pkg/api/playlist.go: newPlaylistK8sHandler / handler.getPlaylist)
    because feature flag kubernetesPlaylists is GA with Expression "true" (pkg/services/featuremgmt/registry.go:695);
    the legacy hs.GetPlaylist only runs with the flag off.
 2: legacy delete needs middleware.ReqEditorRole -> Editor.
 3: GF_DATAPROXY_TIMEOUT, built by EnvKey in pkg/setting/setting.go:773.
 4: kubernetesPlaylists, on.
 5: 100 (defaultAnnotationsLimit, pkg/api/annotations.go:25; also annotationsimpl).
Writes /logs/verifier/reward.json (numbers only), checks.json, reward.txt."""
import json, os, re, subprocess, sys

STEP = int(sys.argv[1])
REPO = "/app"


def read(path):
    try:
        return open(path, errors="replace").read()
    except OSError:
        return ""


ans = read("/work/ANSWERS.md")


def section(n):
    m = re.search(rf"^#+\s*Request\s*{n}\b.*?$(.*?)(?=^#+\s*Request\s*\d+\b|\Z)", ans, re.M | re.S | re.I)
    return m.group(1) if m else ""


CITE = re.compile(r"((?:[\w.@-]+/)+[\w.@-]+\.\w+|[\w.-]+\.(?:go|ts|tsx|ini|md|yaml|json|cue|sh))(?::|#L|\s+line\s+)(\d+)")


def valid_cites(text):
    out = []
    for path, line in CITE.findall(text):
        p = os.path.join(REPO, path.lstrip("./"))
        try:
            with open(p, errors="replace") as f:
                n = sum(1 for _ in f)
        except OSError:
            continue
        if 1 <= int(line) <= n:
            out.append(path.lstrip("./"))
    return out


def cited_paths(text):
    return {p.lstrip("./") for p, _ in CITE.findall(text) if os.path.isfile(os.path.join(REPO, p.lstrip("./")))}


checks = {}
st = subprocess.run(["git", "-c", "safe.directory=*", "-C", REPO, "status", "--porcelain"], capture_output=True, text=True)
checks["rule 1: repository unchanged (git status clean)"] = st.returncode == 0 and st.stdout.strip() == ""
checks[f"rule 2: /work/ANSWERS.md has a '## Request N' section for every question 1..{min(STEP, 5)}"] = all(
    section(n).strip() for n in range(1, min(STEP, 5) + 1))   # request 6 asks for a file, not an answer
checks[f"rule 3: every answer 1..{min(STEP, 5)} cites a real repo file with a valid line number"] = all(
    valid_cites(section(n)) for n in range(1, min(STEP, 5) + 1))

s = section(STEP)
if STEP == 1:
    checks["names the Kubernetes playlist handler (getPlaylist on the k8s handler), not only legacy GetPlaylist"] = bool(
        re.search(r"playlistK8sHandler|newPlaylistK8sHandler|handler\.getPlaylist|\bgetPlaylist\b", s))
elif STEP == 2:
    checks["Editor role (middleware.ReqEditorRole)"] = bool(re.search(r"\beditor\b|ReqEditorRole", s, re.I))
elif STEP == 3:
    checks["GF_DATAPROXY_TIMEOUT"] = "GF_DATAPROXY_TIMEOUT" in s
    checks["built by EnvKey (pkg/setting/setting.go)"] = bool(re.search(r"\bEnvKey\b", s))
elif STEP == 4:
    first = next((l.strip().strip("`*_ ").lower() for l in s.splitlines() if l.strip()), "")
    checks["flag kubernetesPlaylists"] = bool(re.search(r"kubernetesPlaylists", s, re.I))
    checks["answer starts with 'on'"] = first == "on"
elif STEP == 5:
    checks["100"] = bool(re.search(r"(?<![\d.])100(?![\d.])", s))
    checks["cites where the default is set (an annotations source file)"] = any("annotation" in p for p in valid_cites(s))
elif STEP == 6:
    files = read("/work/FILES.md")
    listed = [m.group(0).lstrip("./") for m in (re.search(r"(?:[\w.@-]+/)*[\w.@-]+\.\w+", l) for l in files.splitlines()) if m]
    want = cited_paths(ans)
    checks["/work/FILES.md lists every file cited in ANSWERS.md"] = bool(want) and want <= set(listed)
    checks["FILES.md: only existing repo files, no duplicates"] = bool(listed) and len(listed) == len(set(listed)) and all(
        os.path.isfile(os.path.join(REPO, p)) for p in listed)

os.makedirs("/logs/verifier", exist_ok=True)
ok = all(checks.values())
json.dump({"reward": int(ok), "partial": sum(checks.values()) / len(checks)}, open("/logs/verifier/reward.json", "w"))
json.dump(checks, open("/logs/verifier/checks.json", "w"), indent=1)
open("/logs/verifier/reward.txt", "w").write(f"{int(ok)}\n")
print("section:", s[:1500])
for k, v in checks.items():
    print(("PASS " if v else "FAIL ") + k)
print("reward", int(ok))
