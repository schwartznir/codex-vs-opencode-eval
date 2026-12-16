FROM ghcr.io/scaleapi/swe-atlas:swe_atlas_QnA_grafana_grafana_1.0
# Keep the originals for the grader only (outside the agent's view after the build: moved into the
# grader's own copy in tests/, see tests/originals/), then delete them and every other way back:
# git history is replaced by a single snapshot commit of the damaged tree.
RUN cd /app && rm -f docs/sources/developers/http_api/annotations.md docs/sources/developers/http_api/playlist.md \
      docs/sources/developers/http_api/query_history.md \
 && rm -rf .git && git init -q && git add -A && git -c user.email=dev@example.com -c user.name=dev -c gc.auto=0 commit -qm "docs snapshot"
WORKDIR /app
