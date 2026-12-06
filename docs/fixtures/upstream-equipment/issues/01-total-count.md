# 01: Count all loans

**What to build:** Give the equipment CLI a count subcommand that reports how many loans are recorded in the current SQLite database.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] The count command exits 0 and prints a single decimal integer followed by a newline.
- [ ] An empty database prints zero.
- [ ] All recorded loans count regardless of due date. Repeated equipment labels count once per recording.
- [ ] Cover empty and populated databases through the public CLI subprocess using real temporary SQLite storage. Existing commands continue to pass their regression tests.
