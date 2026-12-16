"""Grader for realwork-docs/grafana-restore-api-docs. Per restored page (same path as the original):
  - the file exists and has Hugo front matter with a title,
  - EVERY endpoint of the original page is documented (method + path; path parameters in any common
    notation, e.g. :uid, {uid}, <uid>, or an example value),
  - at least 80% of the original page's parameter / body-field names appear.
reward = 1 iff all 3 pages pass. partial = share of all facts found. Facts were taken from the original
pages (Grafana commit 4550cfb5b72) by hand. Usage: grade.py [docs_dir]"""
import json, os, re, sys

DOCS = sys.argv[1] if len(sys.argv) > 1 else "/app/docs/sources/developers/http_api"
P = "<p>"   # a path parameter
PAGES = {
    "annotations.md": {
        "endpoints": [("GET", "/api/annotations"), ("POST", "/api/annotations"), ("POST", "/api/annotations/graphite"),
                      ("PUT", f"/api/annotations/{P}"), ("PATCH", f"/api/annotations/{P}"),
                      ("DELETE", f"/api/annotations/{P}"), ("GET", "/api/annotations/tags")],
        "names": ["from", "to", "limit", "alertId", "dashboardId", "dashboardUID", "panelId", "userId", "type",
                  "tags", "tag", "text", "time", "timeEnd", "what", "data"],
    },
    "playlist.md": {
        "endpoints": [("GET", "/api/playlists"), ("GET", f"/api/playlists/{P}"), ("GET", f"/api/playlists/{P}/items"),
                      ("POST", "/api/playlists"), ("PUT", f"/api/playlists/{P}"), ("DELETE", f"/api/playlists/{P}")],
        "names": ["query", "limit", "name", "interval", "items", "type", "value", "order", "title",
                  "dashboard_by_uid", "dashboard_by_tag", "uid"],
    },
    "query_history.md": {
        "endpoints": [("POST", "/api/query-history"), ("GET", "/api/query-history"),
                      ("DELETE", f"/api/query-history/{P}"), ("PATCH", f"/api/query-history/{P}"),
                      ("POST", f"/api/query-history/star/{P}"), ("DELETE", f"/api/query-history/star/{P}")],
        "names": ["datasourceUid", "queries", "searchString", "sort", "onlyStarred", "page", "limit", "from", "to",
                  "time-asc", "time-desc", "comment", "starred", "totalCount"],
    },
}
PARAM = r"(?::\w+|\{\w+\}|<\w+>|\$\w+|[A-Za-z0-9_\-\"]+)"
END = r"(?=$|[\s`?\"'\)\]|,;])"


def endpoint_re(method, path):
    segs = [PARAM if s == P else re.escape(s) for s in path.strip("/").split("/")]
    return re.compile(rf"\b{method}\s+/" + "/".join(segs) + r"/?" + END, re.M)


def grade(docs):
    checks, found, total = {}, 0, 0
    for page, spec in PAGES.items():
        text = ""
        try:
            text = open(os.path.join(docs, page), errors="replace").read()
        except OSError:
            pass
        fm = re.match(r"\s*---\n(.*?)\n---", text, re.S)
        ep = [endpoint_re(m, p).search(text) is not None for m, p in spec["endpoints"]]
        nm = [re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", text) is not None for n in spec["names"]]
        missing = [f"{m} {p}" for (m, p), ok in zip(spec["endpoints"], ep) if not ok]
        checks[f"{page}: restored with front matter + title"] = bool(fm and re.search(r"^title:", fm.group(1), re.M))
        checks[f"{page}: every endpoint documented ({sum(ep)}/{len(ep)}; missing {missing})"] = all(ep)
        checks[f"{page}: >= 80% of parameter/field names ({sum(nm)}/{len(nm)})"] = sum(nm) >= 0.8 * len(nm)
        found += sum(ep) + sum(nm) + bool(text); total += len(ep) + len(nm) + 1
    return checks, found / total


if __name__ == "__main__":
    checks, partial = grade(DOCS)
    ok = all(checks.values())
    out = "/logs/verifier"
    if os.path.isdir("/logs") or DOCS.startswith("/app"):
        os.makedirs(out, exist_ok=True)
        json.dump({"reward": int(ok), "partial": round(partial, 4)}, open(f"{out}/reward.json", "w"))
        json.dump(checks, open(f"{out}/checks.json", "w"), indent=1)
        open(f"{out}/reward.txt", "w").write(f"{int(ok)}\n")
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    print("partial", round(partial, 3), "reward", int(ok))
