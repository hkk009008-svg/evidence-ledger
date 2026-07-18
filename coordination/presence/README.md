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

This repo uses one controller for the working tree; parallel workers must not
write the same paths concurrently. This directory retains only the active-writer
collision signal from the former runtime-specific process bundle. ADR-008
records that retirement and preserves these coordination primitives.
