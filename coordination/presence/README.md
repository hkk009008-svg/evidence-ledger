# Presence files — active-writer signal for this working tree

An agent session that is (or is about to be) writing in this repository copies
`SEAT.md.template` to `<session-name>.md` in this directory and keeps it
current. Any other session can then answer "is another writer active on this
tree, and where?" from an artifact instead of forensics (file mtimes, `ps`).
The failure mode this guards against is two sessions editing one working tree
at once — which this repo has already near-missed twice (DECISIONS.md ADR-001).

- Check this directory (and `coordination/locks/*.lock`) **before** editing the
  main checkout; prefer a dedicated `git worktree` for parallel work.
- Presence files are runtime state: gitignored, one per live session; only
  `SEAT.md.template` and this README are committed.
- A presence file is a snapshot, not authority — trust `git log` over prose.
- Companion primitive: `coordination/bin/claim-lock` / `release-lock` for
  path-scoped mutual exclusion.

This repo runs a single controller session with ephemeral subagents plus
independent Codex verification (see CLAUDE.md, "Operating model"). The origin
bundle's multi-seat presence/mailbox protocol was deliberately not bound here
(ADR-001); this directory keeps only the collision-signal atom.
