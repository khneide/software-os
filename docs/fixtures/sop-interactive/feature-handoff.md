# `limitFunction` count properties

Recorded December 6, 2026 at 02:06 PST. Recheck the branch, revision, and working tree before resuming.

## Scope

Add live, read-only numeric `activeCount` and `pendingCount` properties to the callable returned by the public named export `limitFunction(fn, options)`. They report the number of calls running and waiting, respectively. Preserve the callable's argument and result handling, configured concurrency, and `clearQueue()` behavior, including `rejectOnClear`. Keep the runtime, TypeScript declaration, and README aligned.

The approved test boundary is the returned callable. The new AVA test in `test.js` schedules two real calls at concurrency one and releases them with explicit promise signals. It checks idle, queued, promoted, and drained counts, preserved results, and read-only access. Existing AVA tests exercise queue clearing and concurrency.

## Checkout state

The p-limit 7.3.3 checkout is on `main` at `a8a6fbec4e0e866d6d779b10889bb4f5567e70eb` (`Meta tweaks`). The baseline had a clean tracked tree and pre-existing untracked `.agents/` and `AGENTS.md`. This session modified `test.js` and added this untracked handoff. The first red checkpoint is complete. Runtime, declarations, and README are pending. Per `AGENTS.md`, leave the worktree uncommitted. Only maintainers create Git commits.

## Verification

Run these commands from the checkout root. Dependencies are installed and the checks below used Node.js v24.15.0.

```sh
npm test
./node_modules/.bin/ava test.js --match='limitFunction exposes live read-only counts'
./node_modules/.bin/xo test.js
git diff --check
```

- Before the edit, `npm test` exited 0 with 30 AVA tests passing and `tsd` passing. XO emitted one existing `no-warning-comments` warning in `scripts/benchmarker.js`.
- After the edit, the focused AVA command exited 1 with exactly one test failure. The queued snapshot was `[undefined, undefined]` instead of `[1, 1]`. The existing wrapper exposes `clearQueue` and the underlying limiter already tracks both counts.
- The focused XO check and `git diff --check` produced no diagnostics.

## Next action

Once implementation resumes, reproduce the red test and expose getter-only properties on the returned callable in `index.js` that read the existing limiter's counts. Extend the `limitFunction` return type in `index.d.ts` to include the two existing readonly members alongside `clearQueue`, and document the properties under the `limitFunction` API in `readme.md`. Run the focused AVA command to confirm green, then `npm test` and `git diff --check`.

Suggested skills for resuming are `software-os` (Resume) and `tdd` for the green step at the approved public boundary.
