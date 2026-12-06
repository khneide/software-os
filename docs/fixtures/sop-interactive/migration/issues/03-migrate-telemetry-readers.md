# 03: Migrate telemetry metric readers

**What to build:** Source the published telemetry gauge from `runningCount`. See the [migration spec](../spec.md).

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] All telemetry metric readers use `runningCount`.
- [ ] The published gauge retains its name and tracks the same count as work starts and completes.
- [ ] Run `npm test` (XO, AVA, and tsd) and any applicable consumer acceptance checks before landing.
