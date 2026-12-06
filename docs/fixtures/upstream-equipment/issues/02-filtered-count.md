# 02: Count overdue loans as of a date

**What to build:** Add an optional `--as-of YYYY-MM-DD` argument to the equipment CLI count command so a coordinator can get the number of loans overdue on a chosen date.

**Blocked by:** 01: Count all loans

**Status:** ready-for-agent

- [ ] A valid date counts only loans with due dates strictly earlier than the supplied date. Loans due on that date or later are excluded.
- [ ] A successful filtered count exits 0 and prints a single decimal integer followed by a newline, including zero when no loans match.
- [ ] A malformed or impossible date exits 2, reports a usage error on standard error, and prints no count on standard output.
- [ ] Omitting the argument still counts all loans. Verify the filter boundary, zero matches, invalid dates, and unfiltered behavior through the public CLI subprocess using real temporary SQLite storage.
