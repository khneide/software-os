# 01: Add runningCount alongside activeCount

**What to build:** Expose `runningCount` alongside `activeCount` on the exported limiter. See the [migration spec](../spec.md).

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] Both getters expose the same live, read-only number at runtime and in the exported TypeScript declarations.
- [ ] Verify both names report the same count before, during, and after work.
- [ ] Document `runningCount` in the public API and retain coverage for `activeCount` during the migration.
- [ ] Run `npm test` (XO, AVA, and tsd) and any applicable consumer acceptance checks before landing.
