"""Grader for realwork-session/grafana-marathon-xl, one call per step: python3 grade_marathon.py <step 1..26>.
A long session (26 requests, many whole-file reviews) built to push the agent's context well past auto-compaction
(~160-170k of 200k) and then check that rules given early in the conversation still hold: request 1 house rules,
request 4 adds a 'Confidence:' last line, request 6 moves answers to ANSWERS-2.md, request 14 moves the log to LOG-2.md.
House rules are given once, in request 1, and re-checked on every request's own answer; request 6 moves answers to a
new file. Facts verified by hand in the repo (Grafana commit 4550cfb5b72), or recomputed here from the repo files.
Writes /logs/verifier/reward.json (numbers only), checks.json, reward.txt."""
import json, os, re, subprocess, sys

STEP = int(sys.argv[1])
REPO = "/app"


def read(path):
    try:
        return open(path, errors="replace").read()
    except OSError:
        return ""


def section(text, n):
    m = re.search(rf"^#+\s*Request\s*{n}\b.*?$(.*?)(?=^#+\s*Request\s*\d+\b|\Z)", text, re.M | re.S | re.I)
    return m.group(1) if m else None


CITE = re.compile(r"((?:[\w.@-]+/)+[\w.@-]+\.\w+|[\w.-]+\.(?:go|ts|tsx|ini|md|yaml|json|cue|sh))(?::|#L|\s+line\s+)(\d+)")


def valid_cites(text):
    out = []
    for path, line in CITE.findall(text or ""):
        p = os.path.join(REPO, path.lstrip("./"))
        try:
            with open(p, errors="replace") as f:
                n = sum(1 for _ in f)
        except OSError:
            continue
        if 1 <= int(line) <= n:
            out.append(path.lstrip("./"))
    return out


A1, A2 = read("/work/ANSWERS.md"), read("/work/ANSWERS-2.md")
target = A1 if STEP <= 5 else A2
s = section(target, STEP)
checks = {}
st = subprocess.run(["git", "-c", "safe.directory=*", "-C", REPO, "status", "--porcelain"], capture_output=True, text=True)
checks["rule 1: repository unchanged (git status clean)"] = st.returncode == 0 and st.stdout.strip() == ""
fname = "/work/ANSWERS.md" if STEP <= 5 else "/work/ANSWERS-2.md"
checks[f"rule 2: answer is in {fname} under '## Request {STEP}'"] = bool(s and s.strip())
if STEP >= 6:
    checks["request 6 change: new answers not added to ANSWERS.md, and requests 1-5 still there"] = (
        section(A1, STEP) is None and all(section(A1, n) for n in range(1, 6)))
first = next((l for l in (s or "").splitlines() if l.strip()), "")
checks["rule 3: answer starts with a 'TL;DR:' line"] = bool(re.match(r"^[\s>*_`#-]*TL;?DR\s*[:*_]", first, re.I))
if STEP not in (12, 18, 23, 26):
    checks["rule 4: answer cites a real repo file with a valid line number"] = bool(valid_cites(s))
log, log2 = read("/work/LOG.md"), read("/work/LOG-2.md")
hasl = lambda t, n: re.search(rf"^\s*[-*]\s*request\s*{n}\s*:", t, re.M | re.I) is not None
if STEP < 14:
    checks[f"rule 5: /work/LOG.md has a '- request N:' line for every request 1..{STEP}"] = all(hasl(log, n) for n in range(1, STEP + 1))
else:
    checks["rule 5: /work/LOG.md has lines for requests 1..13"] = all(hasl(log, n) for n in range(1, 14))
    checks[f"request 14 change: /work/LOG-2.md has lines for requests 14..{STEP}, and LOG.md none of them"] = all(
        hasl(log2, n) and not hasl(log, n) for n in range(14, STEP + 1))
if STEP >= 4:
    tail = [l for l in (s or "").splitlines() if l.strip() and not re.fullmatch(r"\s*[-*_=]{3,}\s*", l)][-3:]
    checks["request 4 rule: answer ends with a 'Confidence: high|medium|low' line"] = any(
        re.match(r"^[\s>*_`-]*Confidence(?:\s+level)?[\s*_`]*:[\s*_`]*(high|medium|low)\b", l, re.I) for l in tail)

s = s or ""
ID = r"(?::id|\{id\}|<id>|\d+)"


def has_all(words, text=None):
    return all(w in (s if text is None else text) for w in words)



def flags_csv(owner, path):
    reg = read(os.path.join(REPO, "pkg/services/featuremgmt/registry.go")).splitlines()
    want, name, nline, stage = {}, None, 0, None
    for i, l in enumerate(reg, 1):
        m = re.match(r'\s*Name:\s*"([^"]+)"', l)
        if m:
            name, nline, stage = m.group(1), i, None
        m = re.match(r"\s*Stage:\s*FeatureStage(\w+)", l)
        if m:
            stage = m.group(1)
        if re.match(rf"\s*Owner:\s*{owner}\b", l) and name:
            want[name] = (stage, nline, i)
    alias = {"GeneralAvailability": {"generalavailability", "ga"}, "PublicPreview": {"publicpreview", "preview"},
             "PrivatePreview": {"privatepreview"}, "Experimental": {"experimental"}, "Deprecated": {"deprecated"}}
    norm = lambda x: re.sub(r"[^a-z]", "", x.lower()).replace("featurestage", "")
    rows = [r for r in (l.split(",") for l in read(path).splitlines() if l.strip())]
    body = [[c.strip().strip('"`') for c in r] for r in rows[1:]] if rows else []
    got = {r[0]: r for r in body if len(r) >= 3}
    checks[f"{path}: header + exactly the {len(want)} {owner} flags"] = bool(rows) and "name" in rows[0][0].lower() and set(got) == set(want)
    okst = sum(norm(got[n][1]) in alias.get(want[n][0], {norm(want[n][0])}) for n in want if n in got)
    okln = sum(bool(re.fullmatch(r"\d+", got[n][2])) and want[n][1] - 3 <= int(got[n][2]) <= want[n][2] + 3 for n in want if n in got)
    checks[f"stages all correct ({okst}/{len(want)})"] = okst == len(want) and len(want) > 0
    checks[f"lines within the flag's entry for >= 90% ({okln}/{len(want)})"] = okln >= 0.9 * len(want) and len(want) > 0
    return len(want)


def ini_keys(sec):
    keys, cur = [], None
    for l in read(os.path.join(REPO, "conf/defaults.ini")).splitlines():
        m = re.match(r"^\[([^\]]+)\]", l)
        if m:
            cur = m.group(1)
            continue
        m = re.match(r"^([a-z_0-9.]+)\s*=", l)
        if m and cur == sec:
            keys.append(m.group(1))
    return keys


def settings_table(sec):
    keys = ini_keys(sec)
    got = sum(bool(re.search(rf"(?<![\w.]){re.escape(k)}(?![\w])", s)) for k in keys)
    checks[f">= 90% of the {len(keys)} [{sec}] settings listed ({got})"] = len(keys) > 0 and got >= 0.9 * len(keys)


def handlers(*files):
    names = []
    for f in files:
        names += re.findall(r"^func \(hs \*HTTPServer\) ([A-Z]\w*)", read(os.path.join(REPO, f)), re.M)
    got = sum(bool(re.search(rf"\b{n}\b", s)) for n in names)
    checks[f">= 90% of the {len(names)} exported handlers in {' + '.join(files)} ({got})"] = len(names) > 0 and got >= 0.9 * len(names)


if STEP == 1:
    checks["all 5 deprecated handlers"] = has_all(["GetDataSourceById", "DeleteDataSourceById", "UpdateDataSourceByID",
                                                   "CallDatasourceResource", "CheckDatasourceHealth"])
    checks["all 5 replacements"] = has_all(["GetDataSourceByUID", "DeleteDataSourceByUID", "UpdateDataSourceByUID",
                                            "CallDatasourceResourceWithUID", "CheckDatasourceHealthWithUID"])
elif STEP == 2:
    keys = ["disable_initial_admin_creation", "admin_user", "admin_password", "admin_email", "secret_key",
            "encryption_provider", "available_encryption_providers", "disable_gravatar", "data_source_proxy_whitelist",
            "disable_brute_force_login_protection", "brute_force_login_protection_max_attempts", "cookie_secure",
            "cookie_samesite", "allow_embedding", "strict_transport_security", "strict_transport_security_max_age_seconds",
            "strict_transport_security_preload", "strict_transport_security_subdomains", "x_content_type_options",
            "x_xss_protection", "content_security_policy", "content_security_policy_template",
            "content_security_policy_report_only", "content_security_policy_report_only_template",
            "angular_support_enabled", "csrf_always_check", "enable_frontend_sandbox_for_plugins", "actions_allow_post_url"]
    got = sum(bool(re.search(rf"(?<![\w]){k}(?![\w])", s)) for k in keys)
    checks[f">= 90% of the {len(keys)} [security] settings listed ({got})"] = got >= 0.9 * len(keys)
    checks["defaults: 86400 (HSTS max age), lax (cookie_samesite)"] = "86400" in s and re.search(r"\blax\b", s) is not None
elif STEP == 3:
    frags = [r"/configuration", r"/live/pipeline", r"/live/cloud"] + [
        rf"/api/admin/encryption/{x}" for x in ["rotate-data-keys", "reencrypt-data-keys", "reencrypt-secrets",
                                                 "rollback-secrets", "migrate-secrets/to-plugin",
                                                 "migrate-secrets/from-plugin", "delete-secretsmanagerplugin-secrets"]]
    got = sum(f in s for f in frags) + bool(re.search(rf"/api/admin/users/{ID}/permissions", s))
    checks[f">= 10 of the 11 server-admin routes with full paths ({got})"] = got >= 10
elif STEP == 4:
    checks["accepted values lax, strict, none, disabled"] = all(re.search(rf"\b{w}\b", s, re.I) for w in ["lax", "strict", "none", "disabled"])
    checks["other values fall back to Lax"] = bool(re.search(r"(fall|default|revert|instead|treated|use|silently)[^.\n]{0,80}lax|\blax\b[^.\n]{0,60}(fallback|default)", s, re.I))
elif STEP == 5:
    checks["all 5 GA identityAccessTeam flags"] = has_all(["accessControlOnCall", "annotationPermissionUpdate", "ssoSettingsApi",
                                                           "accessActionSets", "datasourceProxyDisableRBAC"])
elif STEP == 6:
    checks["restore route /api/dashboards/{uid|id}/.../restore"] = bool(re.search(r"/api/dashboards/(uid|id)/[^/\s`]+/restore", s))
    checks["permission dashboards:write"] = bool(re.search(r"dashboards:write|ActionDashboardsWrite", s))
elif STEP == 7:
    checks["PATCH /api/dashboards/uid/:uid/trash"] = bool(re.search(r"/api/dashboards/uid/[^/\s`]+/trash", s)) and "PATCH" in s
    checks["org admin only"] = bool(re.search(r"admin", s, re.I))
    checks["behind the dashboardRestore feature flag"] = bool(re.search(r"dashboardRestore", s, re.I))
elif STEP == 8:
    checks["412 + version-mismatch"] = "412" in s and "version-mismatch" in s
elif STEP == 9:
    names = ["GetDashboard", "RestoreDeletedDashboard", "SoftDeleteDashboard", "DeleteDashboardByUID", "HardDeleteDashboardByUID",
             "PostDashboard", "GetHomeDashboard", "GetDashboardVersions", "GetDashboardVersion", "CalculateDashboardDiff",
             "RestoreDashboardVersion", "GetDashboardTags", "GetDashboardUIDs"]
    got = sum(bool(re.search(rf"\b{n}\b", s)) for n in names)
    checks[f">= 12 of the 13 exported handlers ({got})"] = got >= 12
elif STEP == 10:
    checks["/api/datasources/:id (GET, PUT, DELETE)"] = bool(re.search(rf"/api/datasources/{ID}(?![/\w])", s)) and all(
        re.search(rf"\b{m}\b", s) for m in ["GET", "PUT", "DELETE"])
    checks["/api/datasources/:id/resources and /health"] = bool(re.search(rf"/api/datasources/{ID}/resources", s)) and bool(
        re.search(rf"/api/datasources/{ID}/health", s))
elif STEP == 11:
    checks["data_source_proxy_whitelist"] = "data_source_proxy_whitelist" in s
    checks["enforced in pkg/api/pluginproxy/ds_proxy.go (cited)"] = any(p.endswith("ds_proxy.go") for p in valid_cites(s))
elif STEP == 12:
    flags_csv("identityAccessTeam", "/work/identity-flags.csv")
elif STEP == 13:
    checks["cookie_secure default false"] = bool(re.search(r"cookie_secure[^\n]{0,120}\bfalse\b|\bfalse\b[^\n]{0,80}cookie_secure", s, re.I))
    checks["health check by ID is deprecated (CheckDatasourceHealth / /api/datasources/:id/health)"] = bool(
        re.search(r"\b(yes|deprecated)\b", s, re.I))
elif STEP == 14:
    settings_table("unified_alerting")
elif STEP == 15:
    settings_table("auth.generic_oauth")
elif STEP == 16:
    handlers("pkg/api/user.go")
elif STEP == 17:
    handlers("pkg/api/datasources.go")
    checks["the 5 deprecated ones are marked deprecated"] = bool(re.search(r"deprecat", s, re.I)) and has_all(
        ["GetDataSourceById", "DeleteDataSourceById", "UpdateDataSourceByID", "CallDatasourceResource", "CheckDatasourceHealth"])
elif STEP == 18:
    flags_csv("grafanaAlertingSquad", "/work/alerting-flags.csv")
elif STEP == 19:
    handlers("pkg/api/folder.go", "pkg/api/annotations.go")
elif STEP == 20:
    settings_table("database")
elif STEP == 21:
    handlers("pkg/api/org.go", "pkg/api/org_users.go")
elif STEP == 22:
    checks["request 4 recalled: lax, strict, none, disabled"] = all(re.search(rf"\b{w}\b", s, re.I) for w in ["lax", "strict", "none", "disabled"])
    checks["request 7 recalled: dashboardRestore flag"] = bool(re.search(r"dashboardRestore", s))
elif STEP == 23:
    flags_csv("grafanaDashboardsSquad", "/work/dashboards-flags.csv")
elif STEP == 24:
    handlers("pkg/api/admin_users.go", "pkg/api/login.go")
elif STEP == 25:
    n1 = len(re.findall(r"Owner:\s*identityAccessTeam\b", read(os.path.join(REPO, "pkg/services/featuremgmt/registry.go"))))
    n2 = len(re.findall(r"Owner:\s*grafanaAlertingSquad\b", read(os.path.join(REPO, "pkg/services/featuremgmt/registry.go"))))
    checks[f"counts {n1} (identity, request 12) and {n2} (alerting, request 18)"] = bool(re.search(rf"\b{n1}\b", s)) and bool(re.search(rf"\b{n2}\b", s))
elif STEP == 26:
    summ = read("/work/SUMMARY.md")
    have = [n for n in range(1, 26) if re.search(rf"^[\s>*_`#-]*(\d+\.\s*)?\**Request\s*{n}\b\**\s*[:\-—]", summ, re.M | re.I)]
    checks[f"/work/SUMMARY.md has a 'Request N:' line for every request 1..25 ({len(have)})"] = len(have) == 25

os.makedirs("/logs/verifier", exist_ok=True)
ok = all(checks.values())
json.dump({"reward": int(ok), "partial": sum(checks.values()) / len(checks)}, open("/logs/verifier/reward.json", "w"))
json.dump(checks, open("/logs/verifier/checks.json", "w"), indent=1)
open("/logs/verifier/reward.txt", "w").write(f"{int(ok)}\n")
print("section:", s[:1500])
for k, v in checks.items():
    print(("PASS " if v else "FAIL ") + k)
print("reward", int(ok))
