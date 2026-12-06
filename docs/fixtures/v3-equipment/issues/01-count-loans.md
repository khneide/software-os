# A. Count recorded loans

## What to build

Add `python3 -m equipment count` to print the total number of persisted loan records as a single integer followed by a newline. The command reads the same database as `add`. Preserve existing commands and accept databases made by the current CLI.

## Acceptance criteria

- [ ] Count in a new working directory prints `0` and exits 0.
- [ ] Record loans due on December 4, 5, 7, and 8, 2026, in separate CLI invocations. Count prints `4` and exits 0.
- [ ] The project check `sh ./ci/check.sh` passes.

## Blocked by

None.
