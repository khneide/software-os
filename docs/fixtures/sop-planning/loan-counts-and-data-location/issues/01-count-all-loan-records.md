# 01: Count all loan records

**What to build:** Give the coordinator a total of all saved loan records with `python3 -m equipment count`. See the [approved spec](../spec.md).

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] An empty database prints `0` and exits successfully.
- [ ] After two separate `add` invocations with the same equipment label, a later count prints `2` and exits successfully.
- [ ] Verify through the public CLI with real SQLite in a temporary directory and add a README usage example.
