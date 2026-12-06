# C. Document the database location

## What to build

Add `docs/database-location.md`. Explain that the CLI stores `loans.sqlite3` in the directory from which it runs, that use from a different working directory uses a different database, and that users should run commands from the same directory to see the same records.

## Acceptance criteria

- [ ] The new page explains the filename, current-working-directory behavior, and how to reuse the same loan records.
- [ ] This ticket changes only `docs/database-location.md` and passes `sh ./ci/check.sh`.

## Blocked by

None.
