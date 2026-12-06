# Equipment loan counts

Status: ready-for-agent

## Problem Statement

The volunteer coordinator needs to know how many loans have been recorded, how many were overdue on a chosen date, and where the loan records are stored.

## Solution

Add a count command with an optional report date and document the local SQLite database in the README.

## User Stories

1. As a volunteer coordinator, I want a total count so I can see how many loans have been recorded.
2. As a volunteer coordinator, I want a count for a chosen date so I can see how many loans were overdue then.
3. As a volunteer coordinator, I want to know where the database is stored so I can locate the data used by the CLI.

## Implementation Decisions

- The count command prints one integer followed by a newline. With no date, it counts every recorded loan, including repeated equipment labels.
- The optional as-of date uses existing YYYY-MM-DD validation. Overdue loans have a due date strictly earlier than the chosen date. A count with no matches prints zero.
- The README explains the database filename, its location relative to the working directory, its creation on first use, and Git's ignore rule.

## Testing Decisions

Exercise the public CLI with a real SQLite database in a temporary working directory, following the existing CLI tests. Cover empty counts, persisted loans, repeated labels, date boundaries, and invalid dates. Verify the documented location by using the CLI from a temporary directory.

## Out of Scope

Return tracking, database configuration, schema changes, and changes to existing reports.

## Further Notes

The date filter extends the total count command. Storage documentation can proceed independently.
