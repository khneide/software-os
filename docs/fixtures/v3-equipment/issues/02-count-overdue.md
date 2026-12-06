# B. Count overdue loans

## What to build

Add optional `--as-of YYYY-MM-DD` to `python3 -m equipment count`. The count includes loans due strictly before that date. Reuse the CLI's existing date validation and leave the no-date behavior intact.

## Acceptance criteria

- [ ] Given loans due December 4, 5, 7, and 8, 2026, `python3 -m equipment count --as-of 2026-12-05` prints `1` and exits 0.
- [ ] `python3 -m equipment count` still prints `4` for the same database.
- [ ] An invalid date such as `2026-02-30` produces no count and exits 2.
- [ ] Existing detailed overdue and due-soon results remain correct, and `sh ./ci/check.sh` passes.

## Blocked by

[A. Count recorded loans](01-count-loans.md)
