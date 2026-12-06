# 03: Show the loan data location

**What to build:** Show the coordinator the absolute path to the SQLite database used from the current working directory with `python3 -m equipment data-path`. See the [approved spec](../spec.md).

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] In a fresh working directory, the command prints the absolute path to its `loans.sqlite3` file and exits successfully without creating the file.
- [ ] After recording a loan from that directory, the command prints the same path, which now points to the database created by `add`.
- [ ] Verify through the public CLI in a temporary directory and add a README usage example.
