# 02: Count overdue loans on a chosen date

**What to build:** Extend the count command with an optional as-of date so the coordinator can count overdue loans.

**Blocked by:** 01.

**Status:** ready-for-agent

- [ ] Counts each loan due strictly before the supplied date.
- [ ] Prints zero when no loans match.
- [ ] Rejects invalid dates using the CLI's existing YYYY-MM-DD validation.
