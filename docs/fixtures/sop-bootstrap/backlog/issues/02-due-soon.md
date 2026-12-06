# 02: List equipment due soon

**What to build:** List existing loans due from a supplied report date through that date plus a supplied nonnegative number of days. See the [shared spec](../spec.md).

**Blocked by:** [01: Record loans and list overdue equipment](01-overdue-loans.md)

**Status:** ready-for-agent

- [ ] For two days from 2026-12-05, include due dates 2026-12-05 and 2026-12-07. Exclude 2026-12-04 and 2026-12-08.
- [ ] For zero days, include only loans due on the supplied date. Reject negative day counts.
- [ ] Verify through public CLI subprocesses and temporary SQLite storage. Preserve overdue behavior.
