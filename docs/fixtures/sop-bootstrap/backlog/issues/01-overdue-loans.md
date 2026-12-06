# 01: Record loans and list overdue equipment

**What to build:** Provide a local CLI to record equipment loans in SQLite and list overdue loans for a supplied date. See the [shared spec](../spec.md).

**Blocked by:** None (can start immediately)

**Status:** resolved

- [x] Record a loan with an equipment label and due date and retrieve it in a later CLI subprocess using the same temporary SQLite database.
- [x] Include the loan the day after its due date. Exclude it on its due date and before.
- [x] Report explicitly when no loans qualify.

## Delivery

Implementation revision `a7190fd05c87570da3a9d3087988ca5e58603a0d`. Verified with `sh ./ci/check.sh`.
