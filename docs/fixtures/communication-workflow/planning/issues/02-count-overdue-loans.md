# 02: Count overdue loans

**What to build:** Let the equipment coordinator run `python3 -m equipment overdue --as-of YYYY-MM-DD --count` to count saved loans due strictly before the selected date. Preserve the existing date validation and default list.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] With two loans due on 2026-12-04, `overdue --as-of 2026-12-05 --count` exits successfully and prints exactly `2\n`.
- [ ] With only a loan due on 2026-12-05, counting overdue loans as of 2026-12-05 prints exactly `0\n`.
- [ ] With only a loan due on 2026-12-06, counting overdue loans as of 2026-12-05 prints exactly `0\n`.
- [ ] In a fresh working directory, `overdue --as-of 2026-12-05 --count` exits successfully and prints exactly `0\n`.
- [ ] `overdue --count` exits with status 2 and reports that `--as-of` is required.
- [ ] `overdue --as-of 2026-02-29 --count` exits with status 2 and reports `use a valid date in YYYY-MM-DD format`.
- [ ] Without `--count`, the overdue list still prints the due date and equipment label for each match, ordered by due date and then recording order.
- [ ] Without `--count`, a report with no matches still prints exactly `No overdue loans.\n`.
- [ ] Verify the CLI outcomes through subprocesses with real SQLite in temporary working directories using the existing schema.
- [ ] Include a `python3 -m equipment overdue --as-of 2026-12-05 --count` usage example in the README.
