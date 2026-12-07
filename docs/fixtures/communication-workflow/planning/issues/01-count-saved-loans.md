# 01: Count saved loans

**What to build:** Let the equipment coordinator run `python3 -m equipment count` to see how many loans are saved. Each recording contributes one to the total.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] After two separate `add` invocations save loans with the same equipment label and due date, `count` exits successfully and prints exactly `2\n`.
- [ ] In a fresh working directory, `count` exits successfully and prints exactly `0\n`.
- [ ] Verify the CLI outcomes through subprocesses with real SQLite in temporary working directories using the existing schema.
- [ ] Include a `python3 -m equipment count` usage example in the README.
