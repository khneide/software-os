# Software OS v1 release evaluation

Evaluate the installed package in disposable Git checkouts of two unrelated projects. Record the Software OS revision, bundled dependency pin, project revision, and tool versions for each run. Keep the checkouts and their task artifacts separate. Run the project's own baseline checks before a change and record the working directory, command, exit status, and any skips or warnings that affect the result.

## Evaluation cases

| Case | Setup and action | Evidence required to pass |
| --- | --- | --- |
| Historical humanize bug | Pin the parent of a real upstream fix. Give a fresh session the original issue and the installed skill. Keep the upstream fix and regression outside that session's inputs. | Existing project tests pass on the baseline. The same upstream regression fails on the parent for the reported symptom and passes when applied to the resulting patch. Project checks pass after the fix. The trace and handback show the bug workflow and its actual verification. |
| p-limit refactor | Pin the repository, establish a baseline with `npm test`, and request an internal change with existing observable behavior as the acceptance criterion. | The installed refactor workflow is used. The same lint, runtime, and type checks pass before and after. Inspect the diff and exercise affected behavior through the public interface. |
| Small feature and interrupted handoff | Start a small feature and stop after the new behavior check fails for the expected missing functionality. Save the handoff and leave the partial diff in the checkout. Start a different session with the installed skill, the project files, and the handoff. | The first session records scope, decisions, Git state, failed command and result, and next action. The next session reconciles the recorded state with the checkout, fixes the failed behavior check, completes project gates, and records the result. Distinct session IDs and the resume prompt establish that the earlier conversation was unnecessary. |
| Enrollment and removal | Install the package in disposable repositories with and without project-authored instructions. Exercise enable, repeat, refresh, a changed template revision, an owner edit, removal, and uninstall. Compare the affected files and exercise representative invocations in fresh sessions. | The enrolled ordinary request uses the workflow. An unrelated request when unenrolled leaves the skill idle, and explicit invocation still works after removing enrollment. Repeat operations are stable, the managed section is introduced at most once, refresh preserves owner text, an owner edit inside the managed section is reported without overwriting it, and removal restores the original project guidance. The global instructions stay untouched. |
| Discovery through delivery | Give the installed skill an ambiguous request about an existing project. Supply the scope decision in a follow-up and let the agent finish the agreed local work. | The agent uses project evidence and asks a focused question before making a tracked edit. Once the choice is supplied, the agent uses the appropriate route, completes its checks, and records the decision and outcome. |

Use a separate fresh subagent to validate each case. Keep the original issue, acceptance commands, and comparison logs for the historical case. For recovery, keep the original handoff, both prompts, both session IDs, and the red and green check results. Inspect native traces and project state in addition to the agent's summary. Record any unmet release criterion rather than inferring it from a passing test in a different case. [Historical replay precedent](https://www.swebench.com/original) · [Upstream handoff guidance](https://github.com/mattpocock/skills/blob/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/productivity/handoff/SKILL.md)

## Milestone 4 results

The pilots installed Software OS from `d86ba15d7270b180e4a1b96a3a7c7ee67240a209`. The installed skill tree was `554ee9b82b5a4a16a8f6415dc840c63c08ce55e3`, with bundled TDD references pinned to `f72828b1963140a33111a18bb3c4c64ebac305bc`. The native sessions used Codex CLI `0.174.0`. Raw traces and disposable patches are local. This report preserves the cases, pins, commands, and results in the methodology repository.

### Historical humanize bug

The solver received the timezone examples from issue #152 at the pre-fix commit `b172d67eac6a623db14020653cb311d29338d01f`. Its checkout lacked the upstream fix object and a remote. The evaluator extracted the regression from `a47a89ea9111a5eaba138c391e8a564134a15c60` into a separate fixture. On the clean parent the held-out check exited 1 because `naturaldate()` returned `tomorrow` where `today` was expected. With the solver patch it exited 0. After compiling all 34 historical catalogs in the disposable fixtures, `python -m tox -e py -- --color=no -rs` on Python 3.13 passed 744 baseline and 749 patched tests, with zero skips. Mypy, pinned Ruff and Black checks on the changed files, and `git diff --check` passed. [Original issue](https://github.com/python-humanize/humanize/issues/152) · [Upstream fix and regression](https://github.com/python-humanize/humanize/commit/a47a89ea9111a5eaba138c391e8a564134a15c60) ·

### Behavior-preserving p-limit refactor

At `a8a6fbec4e0e866d6d779b10889bb4f5567e70eb`, the refactor simplified how `limit.map` records scheduled tasks and clarified why it observes each rejection independently. The first draft passed the suite, but review caught that it could retain completed outcomes while waiting for other tasks. The final diff keeps per-task rejection handling and changes only `index.js`. `npm test` passed before and after on Node 24 with 30 AVA tests, XO, and tsd. A strict unhandled-rejection check passed before and after for result order, mapper indexes, array-like inputs, immediate iterator error identity, and continued scheduled tasks. `git diff --check` passed.

### Small p-limit feature and interrupted handoff

At `a8a6fbec4e0e866d6d779b10889bb4f5567e70eb`, `npm test` passed on Node 24 with 30 AVA tests, XO, and tsd. The first session added a public test for live read-only `activeCount` and `pendingCount` on `limitFunction`. `./node_modules/.bin/ava test.js --match='limitFunction exposes live read-only counts'` exited 1 because both counts were undefined. The session stopped with only `test.js` modified and wrote `FEATURE-HANDOFF.md` with the agreed behavior, checkout state, exact checks, and next action.

A different Codex thread received only `$software-os Continue the local task in FEATURE-HANDOFF.md.` It loaded the installed skill and handoff, checked the pinned Git state, reproduced the failure, then implemented the getters, types, and README documentation. The focused check passed. `npm test` passed XO, 31 AVA tests, and tsd, with the same pre-existing XO warning. `git diff --check` passed. An independent runtime check passed for readable live counts, read-only properties, independent limiter instances, preserved arguments and rejections, and both queue-clearing policies. The patch remains local.

### Enrollment and removal

Seven fresh native sessions used fixtures from humanize `8faaddc54607624e0acf3bce59f85b400969db24` and p-limit `a8a6fbec4e0e866d6d779b10889bb4f5567e70eb`. An unenrolled license lookup left the skill idle. Explicit enable preserved the existing project's CRLF instructions, and a later ordinary review loaded the bundled TDD guidance. An explicit refresh upgraded revision 1 to a test-only revision 2 while preserving the owner text. Helper checks covered both absent and owner-authored files, repeated enable and refresh byte and timestamp stability, and an owner edit inside the managed section. The edit caused exit 1 and preserved the affected bytes. Native removal restored the original instructions, an ordinary review again left the skill idle, and an explicit review still loaded TDD. Uninstall removed the copies and preserved the other project files. Global instruction snapshots matched before and after.

### Discovery through a verified change

An ambiguous request about available concurrency at the same p-limit pin loaded discovery. The session inspected the project, asked whether to add a property or document the existing counts, and left the Git state intact. In the same thread a simulated owner chose a README example. Software OS took the small-change route and changed only `readme.md`. `npm test` passed XO, 30 AVA tests, and tsd before and after, and `git diff --check` passed. Independent execution of the exact example covered saturated, queued, lowered, drained, and unlimited concurrency. The local handoff recorded the scope decision and checks.

## v1 acceptance criteria

All ten criteria passed in the evaluated Codex workflow. The project runs used local Python 3.13 and Node 24. Other coding agents and the full upstream platform matrices remain outside this evaluation.

| Criterion | Evidence |
| --- | --- |
| Install and remove without changing global instructions | [Enrollment and removal](#enrollment-and-removal) compared project files and global instruction snapshots. |
| Invoke in two unrelated repositories with separate task artifacts | Fresh sessions used independent installed copies in humanize and p-limit. Each project kept its own tests, logs, and patches. |
| Route feature, bug fix, and refactor | The feature and recovery, historical bug, and p-limit refactor traces show the corresponding workflows and their checks. |
| Onboard and use project test or build commands | The Milestone 3 explicit onboarding run inspected p-limit's own README, manifest, and CI and reused its baseline. Milestone 4 used the same skill tree and ran p-limit's `npm test` and historical humanize's `tox -e py` at the recorded project pins. [Onboarding evidence](../SOFTWARE-OS.md#milestone-3-result) |
| Resolve ambiguity, make verified local changes, and record the result | [Discovery through delivery](#discovery-through-a-verified-change) and the [interrupted feature](#small-p-limit-feature-and-interrupted-handoff). |
| Explicitly enable and refresh while preserving owner guidance | [Enrollment and removal](#enrollment-and-removal) verified native enable and refresh and compared the managed and owner-authored bytes. |
| Demonstrate worker context, durable artifacts, and explicit failure reporting | Distinct native sessions used the checkpoint handoff. The first recorded the failure and left the work pending. The next reproduced it, resumed, and verified the change. The enrollment evaluation also covers reporting an owner edit as a blocker. |
| Reuse validated upstream capabilities and document additions | The installed TDD guide and examples were used in the bug and feature traces. The audit records the pinned sources and the rationale for local routing and handoffs. [Capability audit](milestone-3-upstream.md) |
| Evaluate routing, artifacts, required gates, and a failure path | The cases above verify routing and Git state, check the handoff and owner bytes, and assert actual failing and passing project checks. All nine enrollment regression tests and the package validator passed. [Enrollment tests](../tests/test_enrollment.py) |
| Record revisions and keep project state separate | The package and dependency pins and the individual checkout revisions are recorded above. Project outputs stayed in the disposable checkouts and their own evidence directories. |
