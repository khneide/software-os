# 03: Document the database location

**What to build:** Give equipment CLI users a separate documentation page that explains where to find the SQLite database and how to use the same database across invocations.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] Link the dedicated database location page from the main documentation.
- [ ] Explain that the CLI creates `loans.sqlite3` on first use in its working directory and that Git ignores the database.
- [ ] Explain that running commands from the repository root follows the documented workflow and keeps them on the same database.
- [ ] Check that the link resolves and that the instructions match current CLI behavior.
