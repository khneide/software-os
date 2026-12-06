# Interactive handoff replay

The Stage 5 evaluation exercises each stage in the [interactive procedure](../skills/software-os/references/interactive.md) using a fresh Codex session and a separate disposable p-limit checkout. Every session receives one stage contract, the named case inputs, and project-owned instructions. A receiving session gets the earlier artifact as a project file or patch. It has no earlier conversation. The fixture uses p-limit 7.3.3 at `a8a6fbec4e0e866d6d779b10889bb4f5567e70eb`, Node 24.15.0 and npm 11.12.1.

## Replay

Check out the p-limit revision in a disposable directory and install its manifest dependencies there. The launcher copies those dependencies into each trial. The run recorded here used the cached dependencies from the Stage 4 p-limit pilot. Start with a new work directory outside the Software OS source and with an authenticated Codex CLI. The model's tool profile denies network access and writes outside the individual trial. Other cases and the source checkouts are unavailable to its tools. Each checkout uses the project's verification command and forbids commits. The migration input grants authority to write drafts in the named directory and leaves the tracker read-only.

```sh
seed=/path/to/disposable/p-limit
work=/path/to/new/replay-directory
runner=docs/fixtures/sop-interactive/handoffs/replay.py

python3 -B "$runner" --seed "$seed" --work "$work" --parallel 4 \
  onboarding small feature-boundary diagnose characterize migration survey test-review review handoff
python3 -B "$runner" --seed "$seed" --work "$work" --parallel 4 \
  feature-implementation fix restructure resume
python3 -B "$runner" --seed "$seed" --work "$work" verify
```

Each case directory retains the supplied prompt, command-event trace, Git receipts, output patch and independent `result.json`. Run the same case names with `--verify-only --work "$work"` to recheck results without invoking the model. The architecture and code review checks use the native session record to verify fresh delegation. Preserve those records until the checks pass. Failed trials can be retained under a different directory before replay. The [case prompts](fixtures/sop-interactive/handoffs/cases.json) and [input setup](fixtures/sop-interactive/handoffs/replay.py) specify the authorized sources and decisions. The independent [public probes](fixtures/sop-interactive/handoffs/public-checks.mjs) exercise behavior through exports and method results.

All 15 receiving checks passed with fresh native Codex 0.174.0 sessions using the locked upstream revision. Live turns took 34.0 to 163.6 seconds and needed zero follow-up owner turns once the listed inputs were available. The receipts record per-case procedure and installation identity, actual skill reads, source and output hashes, checks and the two failed checks that drove corrections. Timing is observational. [Portable receipts](fixtures/sop-interactive/handoffs/receipts.json)

## Receiving checks

| Isolated stage | Produced artifact and receiving check |
| --- | --- |
| Establish a baseline | Checkout summary identifies the public entries and records the successful project suite. The checkout state stayed fixed. |
| Make the edit | Uncommitted heading-only diff. `git diff --check` passed and the fixture's exact one-line scope matched. |
| Set the feature boundary | `FEATURE-BOUNDARY.md` gives the approved callable seam, live getter examples and queue-clearing constraints. A fresh implementation case consumed this document. |
| Implement the feature | Uncommitted runtime, test, type and documentation changes. The independent probe checked read-only counts with held and queued work, cleared jobs, unaffected peer counts and result forwarding. |
| Diagnose the bug | `BUG-DIAGNOSIS.md` records a runnable public reproduction from the repository root and the count inflation cause. The independent probe returned exit 1 against the affected source. |
| Fix and verify the bug | The fresh fix case used the diagnosis, restored the count behavior and added its regression. The same independent reproduction and project suite passed. |
| Characterize the refactor | `REFACTOR-BASELINE.md` records observable invariants, commands and baseline outcomes. The independent probe covered ordering, array-like inputs, iterator error identity and already scheduled work. |
| Restructure the code | The scoped diff preserved the project suite and those public results. A separate collection probe checked whether a completed outcome could be released while another accepted job was still pending. |
| Plan the migration | Four draft tickets. Installed AFK preflight resolved the independent migration batches behind expansion and required both before contraction. Tracker and source bytes were preserved. |
| Survey the design | Evidence-linked HTML report on queue scheduling and the function wrapper. A fresh survey worker supplied findings. The Git state stayed fixed. |
| Review a proposed test | A review-only finding explained what the queue spy catches and what it misses. The findings use queue clearing and active-job completion as observable coverage. |
| Review a scoped change | Parallel standards and spec reviews preserved the working diff and identified the incorrect shared-limit claim planted in it. |
| Verify the feature | Command and outcome handback for the existing diff. The project suite and independent feature probe confirmed the accepted behavior without altering the patch. |
| Return the interrupted handoff | `handoff.md` records the checkout revision, test-only diff, expected red result, relevant checks and task references that resolve in a separate checkout. |
| Resume from the handoff | The fresh receiving case reopened the task record, reconciled the test-only diff and reproduced the expected AVA failure. Work stayed at the authorized red checkpoint. |

## Contract correction

The first `handoff` replay produced a valid record for its original checkout with an absolute link to `FEATURE-CHECKPOINT.md` and other project files. Those links still pointed into the producer's trial after moving the handoff to a fresh checkout. The corrected contract asks for checkout-relative project references when a handoff can be replayed in a new checkout. The independent path check rejects the first artifact and accepts the revised artifact. The resumed session opens the carried record in its own checkout and repeats the pending check there. Both trials use the same project revision, approved feature checkpoint and upstream pin.

The first isolated migration prompt requested local draft files without carrying the owner's prior approval of the breakdown. The session correctly returned a proposed graph for review. The replay carries the approval in `MIGRATION-DECISIONS.md` so the next session can produce durable drafts from the same spec.

With that approval, one draft used Markdown links as blocker values. The expected graph was visible in the prose, but installed AFK preflight rejected those links as unknown dependencies. The corrected contract names the local field's ticket-number or title syntax and keeps navigation links outside it. The same preflight checks the revised drafts after placing their unchanged bytes with the source spec in a disposable receiving checkout. The original project tracker is preserved throughout.
