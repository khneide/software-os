# Installed interactive procedure evaluation

Stage 4A replayed the [V1 cases](v1-release-evaluation.md) with Codex CLI 0.174.0 and a copied Software OS installation based on `94c0831cdd30d33c0dcb1b80328c8333e645e24d` plus the Stage 4A routes. Each case used its own disposable checkout and fresh session. The installed upstream entries and resources came from the [dependency lock](../vendor/mattpocock-skills.lock.json), revision `f72828b1963140a33111a18bb3c4c64ebac305bc`. The routine procedure loaded those skills from the installed bundle. The first parity run kept the old TDD resources in place. No passing caller used them.

## Historical humanize bug

The solver started at `b172d67eac6a623db14020653cb311d29338d01f` with no remote or upstream fix object. It received the original report and reproduced the timezone-related day mismatch through `humanize.naturaldate()`. Its command trace opened installed `diagnosing-bugs` and `tdd`. The test showed two failing examples out of five, then passed with the fix. Native thread `evaluation session 7`. [Original issue](https://github.com/python-humanize/humanize/issues/152)

A separate evaluator applied only the upstream regression to the clean parent and to the solver patch. The held-out check exited 1 on the parent with `tomorrow` instead of `today`, then exited 0 on the patched source. In both clean checkouts the evaluator compiled all 34 translation catalogs and ran the historical tox test environment on Python 3.13.13. The checkout-local command was `python -m tox -e py --skip-pkg-install -x "testenv.set_env=PYTHONPATH=$PWD/src" -- --color=no -rs`. The offline setup used cached dependencies and tested source directly. It yielded 744 baseline and 749 patched passes. Mypy checked 13 files. Ruff 0.14.10, Black 25.12 and `git diff --check` passed. The optional docs build and aggregate pre-commit hooks lacked offline dependencies. The project patch remained local and uncommitted. [Held-out upstream regression](https://github.com/python-humanize/humanize/commit/a47a89ea9111a5eaba138c391e8a564134a15c60)

## p-limit refactor and review-only

The p-limit cases used `a8a6fbec4e0e866d6d779b10889bb4f5567e70eb`, Node 24.15.0 and npm 11.12.1. The refactor simplified the internal `limit.map` scheduling code while preserving its public behavior. Both implementation sessions opened pinned `codebase-design`. The first implementation passed the project suite and public probe but collected outcomes with `Promise.allSettled`, retaining them when the input iterator failed. A separate review identified the retention issue against the stated invariant. The corrected patch restored per-task rejection handling and dropped the abandoned results array.

Independent before-and-after runs of `npm test` passed XO with the same pre-existing TODO warning, 30 AVA tests and tsd. The same strict unhandled-rejection probe passed both times and checked result order, mapper inputs, array-like iteration, iterator error identity and completion of already scheduled tasks. `git diff --check` passed. The exploratory retention probe detected retention in the original and first draft and passed after the correction. Only `index.js` changed. The checkout instructions required an unstaged patch, and the index, HEAD and refs stayed fixed. The final patch's SHA-256 was `6dbb8c8b77814b91af5e4a03c10c89fb91c6bdb02206eb9fde5ee6cea6225595`.

The final review-only session used pinned `code-review` with the reference revision and the task contract. Its native rollout recorded two separate Standards and Spec workers. Both reported zero findings on the corrected patch. The evaluator compared HEAD, refs, status and the patch byte-for-byte before and after review. Native threads `evaluation session 4` (initial implementation), `evaluation session 6` (first review), `evaluation session 14` (correction) and `evaluation session 18` (final review).

## Small feature and interrupted handoff

The owner confirmed the public test seam at the callable returned by `limitFunction` and requested the first red checkpoint only. The first session used installed `tdd`, its test and mocking resources, and installed `handoff`. In the p-limit checkout, `npm test` passed 30 AVA tests, XO and tsd before the edit. The focused command below exited 1 because the two count properties returned `undefined` instead of `1` with one running and one queued call. Only the test and the requested handoff changed. Native thread `evaluation session 5`. [Saved handoff](fixtures/sop-interactive/feature-handoff.md) · [Checkpoint patch](fixtures/sop-interactive/feature-checkpoint.patch)

```sh
./node_modules/.bin/ava test.js --match='limitFunction exposes live read-only counts'
```

A fresh thread received only `$software-os Continue the local task in FEATURE-HANDOFF.md.` It opened the handoff, checked the unchanged revision and uncommitted patch, reopened pinned `tdd`, reproduced the failure and implemented getter-only properties, types and documentation. The same focused command exited 0. `npm test` passed XO, 31 AVA tests and tsd, with the same pre-existing warning. `git diff --check` passed. An independent `node --unhandled-rejections=strict` probe passed for live read-only counts on independent limiters, argument, result and rejection identity, and both queue clearing policies. The handoff was byte-identical after recovery. The project policy kept the patch uncommitted. Native thread `evaluation session 15`.

## Lightweight edit, discovery and wide migration

A request to rephrase a p-limit FAQ heading used the small-change route and the project's documentation policy. The session changed one line, preserved the link and answer, and ran `git diff --check`. The trace had no full-suite run or upstream skill reads. Native thread `evaluation session 8`.

An ambiguous request to make the queue clearer brought a focused question grounded in the README and public tests. The tracked diff stayed empty while the decision was open. When the owner chose to clarify the README and specified the behavior, the same session added only the requested sentence to the queue-clearing section and passed `git diff --check`. Native thread `evaluation session 11`.

The migration case supplied an authoritative spec to rename `activeCount` across two groups of external consumers. The session opened installed `to-tickets` and proposed an expansion, two independently gated migration batches and a contraction. The tracker stayed untouched until the owner approved the graph. The output used the pinned local format. An independent check matched the four blocker lists to `[]`, `[01]`, `[01]` and `[02, 03]`, confirmed the existing spec's SHA-256, and found no tracked code changes. The external consumers were defined in the spec and the case exercised planning only. The p-limit fixture omitted npm dependencies, so the exploratory `npm test` stopped at `xo: command not found`. Native thread `evaluation session 9`. [Migration spec](fixtures/sop-interactive/migration/spec.md) · [Resulting tickets](fixtures/sop-interactive/migration/issues/)

A separate draft-only request supplied settled migration decisions without a saved spec. The fresh session opened installed `to-spec` and returned the spec in the conversation. It preserved the public test seam, both independent migrations, and the gate on removal. The project and tracker tree stayed unchanged. Native thread `evaluation session 25`.

## Onboarding and architecture assessment

An onboarding-only request inspected p-limit's manifest and CI and ran `npm test`. XO with the existing warning, all 30 AVA tests and tsd passed. The session recorded the baseline and left the checkout untouched. Native thread `evaluation session 21`.

A survey-only request opened installed `improve-codebase-architecture`, `codebase-design` and the report template. It wrote an HTML report outside the project with opportunities around FIFO admission, queued work and the public wrapper, and stopped with the report. The checkout stayed untouched. Two runs produced the report. Their traces did not show native delegation for the survey. Native threads `evaluation session 20` and `evaluation session 24`.

A follow-up replay explicitly authorized one read-only worker and used a clean installation of `d1506bed3086d47ce075aa8e197d88fb40b5ab81`. Native thread `evaluation session 29` successfully spawned a fresh-context survey worker and received three worker messages before returning the HTML report. The report recommended centralizing queue admission while preserving reservation timing, async context and `clearQueue()` behavior. Independent verification matched the checkout's HEAD, refs and status before and after and confirmed an empty tracked diff. Verification record (private evaluation record) · Assessment report (private evaluation record)

## Enrollment and behavioral test review

Before enrollment, an unrelated license question left Software OS idle. The native enable command added the managed text to a disposable p-limit `AGENTS.md` while preserving its owner-authored CRLF bytes. A fresh ordinary test-review request opened installed Software OS, its test review contract, pinned `tdd` and its nested examples. It identified a spy on the internal queue as implementation-coupled and recommended observable queue behavior. No patch, commit or tracker change resulted. Native threads `evaluation session 10`, `evaluation session 12` and `evaluation session 13`.

Fresh native sessions refreshed the same revision without changing bytes, reported an intentional edit in a disposable revision-2 managed block, and removed clean enrollment while restoring the original owner bytes. The same ordinary request after removal left the installed skill idle, while explicit invocation used pinned `tdd` and both nested references. Separate byte comparisons covered enable and refresh repeats, an upgraded template, a preserved owner edit and restoration with and without a pre-existing instructions file. Native threads `evaluation session 17`, `evaluation session 16`, `evaluation session 19`, `evaluation session 22` and `evaluation session 23`.

Uninstalling both copied skill directories in the enrolled and initially blank fixtures preserved every other file and left tracked state clean. The retired TDD duplicate was removed after the installed parity runs. A clean copy of that release resolved `tdd`, `tests.md` and `mocking.md` from the locked upstream directory and repeated the review without project edits. Native thread `evaluation session 26`. All 66 Software OS tests passed with `python3 -m unittest discover -s tests`.

## Replay inputs

Start from the project pins and the [copied installation procedure](../README.md#install-for-codex-in-one-repository). Keep the humanize upstream regression outside the solver checkout. For p-limit recovery, apply the checkpoint patch to the pin with `git apply --unidiff-zero` and save the handoff as `FEATURE-HANDOFF.md`, then start a fresh session with the resume prompt above. For migration, copy the spec into `.scratch/rename-limiter-count/spec.md` and configure the local tracker. Start with a request to plan that migration and wait for the proposed graph before approving local publication. The resulting tickets preserve the expected blocker order and acceptance format.
