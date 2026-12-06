# Equipment loan reports

**Status:** ready-for-agent

## Problem statement

A volunteer coordinator reviews a paper log to identify late equipment loans.

## Solution

One coordinator uses a local CLI to record equipment loans and run reports for explicit calendar dates.

## User stories

1. As a coordinator, I want to record an equipment label and due date so I can report on the loan later.
2. As a coordinator, I want to see loans due before a supplied date so I can identify which loans are overdue.
3. As a coordinator, I want an explicit empty report so I know when no loans qualify.
4. As a coordinator, I want to see loans due in an upcoming window so I can plan follow-up.

## Implementation decisions

- Use Python's standard library and local SQLite. Records persist across invocations using the same database.
- Accept calendar dates as YYYY-MM-DD. A loan first appears in the overdue report on the day after its due date.
- The follow-up due-soon report includes both endpoints of the window from the supplied date through that date plus the supplied nonnegative number of days.

## Testing decisions

Exercise the public CLI in subprocesses using a temporary SQLite database. Verify persistence, the strict overdue boundary, and the empty result. For due-soon, verify both endpoints, the adjacent dates outside the window, a zero-day window, and continued overdue behavior.

## Out of scope

Borrower details, return tracking, reminders, and shared access. Each recorded loan continues to appear in overdue reports for dates after its due date.

## Tickets

- [01 — Record loans and list overdue equipment](issues/01-overdue-loans.md)
- [02 — List equipment due soon](issues/02-due-soon.md)
