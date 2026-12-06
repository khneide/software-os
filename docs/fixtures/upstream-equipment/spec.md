# Count equipment loans

Status: ready-for-agent

## Problem Statement

A volunteer coordinator can list overdue equipment loans, but has no command that gives the total number of recorded loans or the number overdue on a particular date. Information about where the local SQLite database lives is currently in the main usage instructions.

## Solution

Add an equipment CLI count command that prints the total number of recorded loans. Accept an optional report date to count only loans overdue on that date. Publish a separate page explaining the database location and link to it from the main documentation.

## User Stories

1. As a volunteer coordinator, I want a total count of all recorded loans, so that I can see how many loans are in the database.
2. As a volunteer coordinator, I want each loan recording to count separately, so that repeated equipment labels do not understate the total.
3. As a volunteer coordinator, I want an empty database to report zero, so that I can distinguish an empty loan log from a command failure.
4. As a volunteer coordinator, I want to supply a report date, so that I can see how many loans were overdue on that date.
5. As a volunteer coordinator, I want loans due on the report date or later excluded from the overdue count, so that the count agrees with the overdue list.
6. As a volunteer coordinator, I want a successful count of zero when no loans are overdue, so that I can use the same command on any report date.
7. As a CLI user, I want invalid dates to receive a usage error, so that I can correct my input.
8. As a CLI user, I want a single integer on standard output, so that I can use the count in a script.
9. As a volunteer coordinator, I want a dedicated database location page, so that I can find the SQLite file and use the same loan records across invocations.
10. As an existing CLI user, I want recording and listing commands to behave as before, so that my workflow continues to work.

## Implementation Decisions

- Expose a count subcommand with an optional `--as-of YYYY-MM-DD` argument.
- With no date, count every recorded loan in the existing SQLite database. With a date, count loans whose due date is strictly earlier than that date. Each recording counts separately.
- On success, print a single decimal integer followed by a newline and exit 0. Print zero if there are no matching loans.
- Reuse the existing calendar-date validation. An invalid format or calendar date exits 2 with a usage diagnostic on standard error and no count on standard output.
- Preserve the schema, database location, and behavior of the existing add, overdue, and due-soon commands.
- Document the database filename, how the working directory determines its location, when the CLI creates it, and how running from the repository root keeps invocations on the same database. Link the separate page from the main documentation.

## Testing Decisions

- Test the public CLI in subprocesses with a real SQLite database in a temporary working directory. Use the existing CLI integration tests as prior art, including subprocess assertions for invalid arguments and date boundaries.
- Seed records via the public add command. Assert exit status and output for an empty database, mixed due dates, repeated equipment labels, a filtered result that excludes loans due on or after the report date, a filtered result with zero matches, and invalid dates.
- Run the existing CLI regression suite. Verify the documentation link and check the database-location instructions against current CLI behavior.

## Out of Scope

Changes to the database schema, location, or configuration, and changes to recording or listing behavior.

## Further Notes

The fixture owner approved the subprocess and temporary SQLite testing seam and three implementation tickets. Total count and database documentation can start immediately. Filtered count depends only on total count.
