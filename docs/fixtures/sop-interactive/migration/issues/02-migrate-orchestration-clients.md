# 02: Migrate orchestration scheduling clients

**What to build:** Use `runningCount` in orchestration scheduling clients. See the [migration spec](../spec.md).

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] All orchestration scheduling clients read `runningCount`.
- [ ] Orchestration acceptance checks confirm the expected count while work is running.
- [ ] Run `npm test` (XO, AVA, and tsd) and any applicable consumer acceptance checks before landing.
