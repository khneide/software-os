# 04: Remove activeCount from the public API

**What to build:** Complete the public API rename once both client groups have migrated. See the [migration spec](../spec.md).

**Blocked by:** 02, 03

**Status:** ready-for-agent

- [ ] Confirm both client groups have migrated before removing the `activeCount` runtime getter and exported declaration.
- [ ] Update the remaining library tests, API docs, and recipe examples to use `runningCount`.
- [ ] Verify `runningCount` remains live and read-only and `activeCount` is absent from the public runtime and TypeScript APIs.
- [ ] Run `npm test` (XO, AVA, and tsd) and any applicable consumer acceptance checks before landing.
