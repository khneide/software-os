# Loan counts and data location

Status: ready-for-agent

## Problem Statement

The equipment coordinator needs to know how many loans are recorded, how many are overdue on a chosen date, and where the CLI stores the loan data.

## Solution

Add CLI commands for the total count and database location, and add a count option to the overdue report.

## User Stories

1. As the equipment coordinator, I want to count all saved loan records so that I can see how many recordings are in the database.
2. As the equipment coordinator, I want repeated equipment labels counted per recording so that each loan contributes to the total.
3. As the equipment coordinator, I want an overdue count for a date I choose so that I can see how many loans are late on that date.
4. As the equipment coordinator, I want a zero count for empty results so that I can distinguish an empty result from a command failure.
5. As the equipment coordinator, I want to keep using the overdue list so that I can identify individual overdue loans.
6. As the equipment coordinator, I want the absolute database path even on first use so that I can locate the file the CLI uses from my current directory.

## Implementation Decisions

- `python3 -m equipment count` prints one integer for all saved loan records, including zero for an empty database.
- `python3 -m equipment overdue --as-of YYYY-MM-DD --count` prints one integer for records due strictly before the supplied date. Keep the required date, existing validation, and default listing behavior.
- `python3 -m equipment data-path` prints the absolute path to the working directory’s `loans.sqlite3` without creating the file. The path matches the database used by the other commands.
- Use the existing SQLite schema and saved records. Include a README usage example with each ticket.

## Testing Decisions

Use the existing public CLI integration test seam with real SQLite in temporary directories. Record loans through `add` and check output and exit status in separate invocations. Cover repeated equipment labels, empty results, overdue date boundaries and validation, the existing overdue list, and path reporting before and after database creation.

## Out of Scope

Return tracking, borrower details, shared access, storage configuration, and database migrations.

## Further Notes

The owner approved the behavior, test seam, and independent tickets in the planning conversation.

- [01 — Count all loan records](issues/01-count-all-loan-records.md)
- [02 — Count overdue loans for a chosen date](issues/02-count-overdue-loans.md)
- [03 — Show the loan data location](issues/03-show-loan-data-location.md)
