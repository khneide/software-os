# Settled equipment count behavior

- `python3 -m equipment count` prints the number of saved loans. Each recording counts once, including repeated equipment labels.
- `python3 -m equipment count --as-of YYYY-MM-DD` prints the number of saved loans whose due date is strictly earlier than the supplied date. Loans due on that date are excluded. Invalid dates fail with a diagnostic using the existing CLI date validation.
- Every successful `count` invocation prints exactly one decimal integer followed by a newline. An empty result prints `0\n`.
- Preserve the existing `overdue` and `due-soon` listings and their output.
- Document in the README or a linked page that the CLI creates `loans.sqlite3` in its current working directory on first use. Tell coordinators to run commands from the same directory each time, following the documented repository-root workflow, to keep using the same database. See the target checkout’s README.

## Examples

With two Ladder loans due `2026-12-04` and one Projector loan due `2026-12-05`:

| Command | Expected result |
| --- | --- |
| `python3 -m equipment count` | `3\n` |
| `python3 -m equipment count --as-of 2026-12-05` | `2\n` |
| `python3 -m equipment count --as-of 2026-12-04` | `0\n` |
| `python3 -m equipment count --as-of 2026-02-29` | Nonzero exit with an invalid-date diagnostic |

With an empty database, both count forms print `0\n` when given valid arguments.

Verify through public CLI subprocess tests with real SQLite databases in temporary working directories. Shared access, return tracking, borrower data, schema changes, and a configurable database path are out of scope.
