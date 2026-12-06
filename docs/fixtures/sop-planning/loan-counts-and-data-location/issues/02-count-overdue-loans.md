# 02: Count overdue loans for a chosen date

**What to build:** Give the coordinator an overdue count with `python3 -m equipment overdue --as-of YYYY-MM-DD --count`. See the [approved spec](../spec.md).

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] With records due on December 4, 5, and 6, 2026, the count for December 5 prints `1`.
- [ ] A date with no overdue records prints `0` and exits successfully.
- [ ] A missing or invalid date is rejected with the existing CLI validation behavior.
- [ ] The command without `--count` still lists matching loans in the existing format and order and prints the existing message for no matches.
- [ ] Verify through the public CLI with real SQLite in a temporary directory and add a README usage example.
