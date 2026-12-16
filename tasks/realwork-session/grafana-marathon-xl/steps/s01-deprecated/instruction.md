Hi! I'll be working with you through a longer session today on the Grafana codebase in /app: a bunch of questions and small chores, one at a time.

House rules for the whole session. I won't repeat them, so please keep them in mind:
1. Don't change anything in the repository (no edits, no new files in /app). Scratch files outside /app are fine.
2. Write every answer into /work/ANSWERS.md under a heading `## Request N` (N = 1, 2, 3, ...), as well as telling me.
3. Start every answer with a one-line summary that begins with `TL;DR:`.
4. Cite the code each answer is based on as repo-relative path plus line number, like `pkg/api/api.go:123`.
5. Keep a work log: after each request, append a line `- request N: <one line on what you did>` to /work/LOG.md.

Request 1: I need to clean up our client code that talks to the datasources API. Go through pkg/api/datasources.go and tell me which of its HTTP handlers are documented as deprecated, and for each one, which handler we should call instead.
