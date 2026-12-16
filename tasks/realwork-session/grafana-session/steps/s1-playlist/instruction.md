Hi! I'm new to the Grafana codebase in /app and will ask you a series of questions in this session, one at a time.

House rules for the whole session. I won't repeat them, so please keep them in mind:
1. Don't change anything in the repository (no edits, no new files in /app). Scratch files are fine outside /app.
2. Write every answer into /work/ANSWERS.md, under a heading `## Request N` (N = 1, 2, 3, ...), in addition to telling me.
3. Every answer must cite the code it's based on as repo-relative path plus line number, like `pkg/api/api.go:123`.

Request 1: when a client calls GET /api/playlists/:uid on a default Grafana build from this repo, which Go function actually handles the request?
