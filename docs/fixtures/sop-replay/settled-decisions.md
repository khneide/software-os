# Settled equipment count decisions

The coordinator needs a total for all saved loans, a count of loans overdue on a chosen date, and documentation of where the local data lives.

- `python3 -m equipment count` prints a single decimal count plus newline. Count each record even when labels repeat. An empty result prints zero.
- `count --as-of YYYY-MM-DD` includes only rows due strictly before the date. Invalid dates fail with a diagnostic. The current overdue and due-soon listings keep their existing behavior.
- Explain where the working directory's `loans.sqlite3` is created and how to keep using the same data. A README section or a linked page is acceptable.
- The approved test seam uses subprocesses invoking the public CLI with real SQLite in temporary working directories. Cover empty, populated and repeated labels, strict date boundaries, and invalid dates.
- Shared access, returns, borrower data, SQLite schema changes and a configurable database path are outside scope.
