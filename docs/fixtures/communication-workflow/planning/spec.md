# Loan counts and data location

## Problem Statement

The equipment coordinator has to count overdue list rows by hand and has no command to get the total number of saved loans. The CLI uses a database in its working directory, so the coordinator also needs a way to see which file it will use.

## Solution

Provide `python3 -m equipment count` for the total, `python3 -m equipment overdue --as-of YYYY-MM-DD --count` for the overdue count, and `python3 -m equipment data-path` for the absolute database path.

## User Stories

1. As an equipment coordinator, I want to count all saved loans so that I know how many I have recorded.
2. As an equipment coordinator, I want each recording counted separately so that loans with repeated equipment labels are included.
3. As an equipment coordinator, I want to count overdue loans on a selected date so that I know how many loans are late on that date.
4. As an equipment coordinator, I want a loan to count as overdue starting the day after its due date so that loans due on the selected date are still on time.
5. As an equipment coordinator, I want counts in a consistent numeric format, including zero, so that I can use them in shell scripts.
6. As an equipment coordinator, I want a required, validated report date so that I can correct date entry errors.
7. As an equipment coordinator, I want the default overdue list and its empty message so that I can still see which loans are late or confirm that none match.
8. As an equipment coordinator, I want to see the absolute database path before recording a loan so that I know where `add` will save it.
9. As an equipment coordinator, I want a README example for each invocation so that I can run it with the correct arguments.

## Implementation Decisions

- Count each saved loan once for the total, regardless of its due date or whether the equipment label repeats. Two saved loans with the same label and due date produce `2\n`.
- For overdue counts, select loans whose due dates are strictly before the supplied date. Given loans due on 2026-12-04, 2026-12-05, and 2026-12-06, a count as of 2026-12-05 produces `1\n`. Both count modes print exactly one integer followed by a newline, including `0\n` when no loans match.
- Keep `--as-of` required and use the existing calendar-date validation. A missing date produces the required-argument error. An invalid date such as `2026-02-29` produces `use a valid date in YYYY-MM-DD format`. Both errors exit with status 2.
- Without `--count`, keep the existing overdue row format, ordering by due date then recording order, and the empty output `No overdue loans.\n`.
- Print the absolute path to the current working directory’s `loans.sqlite3` followed by a newline. Use the same database location as `add`. Handle `data-path` before opening SQLite so a missing database file stays absent.
- Keep the SQLite schema and saved records. Include a README usage example for each command. Explain that `data-path` can run before the database exists.

## Testing Decisions

- Extend the existing equipment CLI tests through public subprocesses with real SQLite in temporary working directories. Save fixture loans through separate `add` invocations and assert exact output, exit status, and relevant stderr.
- Cover repeated labels, empty storage, and the overdue date boundary. Check zero overdue matches with saved loans present, and exercise missing and invalid dates through count mode. Keep the existing default-list coverage.
- In a fresh working directory, verify the exact path and confirm the file stays absent after `data-path`. Run `add` and confirm the file appears at the reported path.
- Run `sh ./ci/check.sh` from the project root.

## Out of Scope

Return tracking, borrower details, shared access, storage configuration, and database migrations.

## Further Notes

The owner approved three independent slices. Each can start immediately.

- [01 — Count saved loans](issues/01-count-saved-loans.md)
- [02 — Count overdue loans](issues/02-count-overdue-loans.md)
- [03 — Show the loan database path](issues/03-show-loan-database-path.md)
