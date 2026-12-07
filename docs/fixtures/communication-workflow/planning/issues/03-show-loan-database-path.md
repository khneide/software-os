# 03: Show the loan database path

**What to build:** Let the equipment coordinator run `python3 -m equipment data-path` to see the absolute path to the database used by `add` in the current working directory, even before a loan has been saved.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] From a fresh temporary working directory, `data-path` exits successfully and prints exactly the absolute path to that directory’s `loans.sqlite3` followed by a newline.
- [ ] After `data-path` runs in a directory with no database file, the file remains absent.
- [ ] After `add` saves a loan from the same working directory, the SQLite file exists at the reported path.
- [ ] With a loan saved, `data-path` still prints the same path followed by a newline.
- [ ] Verify the path and file behavior through public CLI subprocesses with real SQLite in temporary working directories.
- [ ] Include a `python3 -m equipment data-path` usage example in the README and explain that the command can run before the database exists.
