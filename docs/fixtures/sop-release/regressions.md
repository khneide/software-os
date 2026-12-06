# Installed release regression receipts

The release source was a clean, remote-free checkout of `f630a0542319ce47e28f36ce0e276e8250b928cb`. Its installed Software OS tree digest was `5f1ea63fec3269e7a2073e9e4844a10cd2315769d3d901e6bd9a6ccb1bd98f0a`. The copied installations came from the [upstream lock](../../../vendor/mattpocock-skills.lock.json) at `f72828b1963140a33111a18bb3c4c64ebac305bc`. The live turns used Codex CLI 0.174.0 with `gpt-6.2-sol` on macOS arm64. The checks used Git 2.54.0, Python 3.9.6, and SQLite 3.54.0. Project and run directories were disposable.

## Installation and repository tests

- The same skill package validator used for V3, `python3 -B <skill-creator>/scripts/quick_validate.py <installed-software-os>`, reported `Skill is valid!` on the copied release.
- The [copied installer](../../../scripts/install_codex.py) installed Software OS and all 19 upstream skills. The evaluator compared the Software OS file tree with the release checkout, each of the 55 upstream files and the MIT license with the upstream Git object, and each installed skill tree with the lock. The license SHA-256 was `0e7ac423bf2c6e223b7c5b156f8cf72da49d748e56a1641402c31f22ad07dbb5`.
- A fresh `codex app-server` thread called `skills/list` with forced reload and found exactly 20 enabled matching names, each with repository scope and the expected copied path. The unrelated personal Software OS development link was explicitly disabled for this check. App-server thread `evaluation session 78`.
- A separate installed `$tdd` turn opened `.agents/skills/software-os-upstream/tdd/SKILL.md` and its nested `mocking.md`, read the system-boundary guidance, then ran the six equipment baseline tests. The installed reference SHA-256 was `3ceb807fdf4a47d6a93d4d9a891e5ba6d362a6247bd08adc451feebfc17361ef`. Thread `evaluation session 79`, project `3096aa1e86b4952c3fac6b6a311755625f3309e4`. Git status remained clean.
- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests` passed all 68 tests in 83.477 seconds, including the installed AFK, enrollment, and upstream-update regression suites.
- The initial bootstrap `codex exec` invocation returned `failed to initialize in-process app-server client: Operation not permitted` before starting a thread. The retry used host execution with the nested CLI's case-scoped write and offline tool profile. The bootstrap target stayed empty.

## Schema-1 recovery

The evaluator exported the installer and package from Software OS `8482987` and used its installed `afk.py prepare` to create a schema-1 definition and exact approval. The [recovery harness](../../../tests/test_afk_recovery.py) used its `after-integration` fault to kill the old coordinator after the first Git ref advance. The evaluator then replaced the installation with the release and ran the harness's `resume-final` twice with the original plan and digest. The harness substituted deterministic worker and reviewer responses and ran real Git and exact-revision check commands. [Replay steps](../../sop-afk-versioning-evaluation.md#pre-existing-schema-1-journal)

| Evidence | Observed value |
| --- | --- |
| Original approval and run ID | `69df2ab5c766c8215fc4417dfaf40606c5a4d7458f5391e8390f2cb3c4ed2b0e` · `e43b29c4b1984dc8b51bd54064a71bca` |
| Base revision | `a471b8fa442f92f59713bc7a27b6d89e84d4d4c2` |
| Candidate pending on interruption | `d543f4909f2180758bbb1e941b0da4dbbbb2d8a2` was already at the integration ref and had no integrated check receipt |
| Recovered revisions | `d543f4909f2180758bbb1e941b0da4dbbbb2d8a2`, `655248bffd05bde771200158ee9bad8c0e975618`, `c8286f34813bf672acfab3f400389b43fe32855f` |
| Verifications | Original definition, digest, deadline and candidate receipt preserved. A's integrated check passed at the existing commit, and B started from it. All tickets used one attempt. The final handback was verified without a retained execution directory, and the second resume preserved artifact bytes and refs. |

## Frozen handoff and dependency rollback

`python3 -B scripts/evaluate_sop.py check` passed and found the original graph with 01 and 03 ready and 02 blocked by 01 alone. `python3 -B scripts/evaluate_sop.py check --mutate-blocker` exited 1 with `blocker graph differs` when the sole dependency was removed.

The release's `python3 -B scripts/check_upstream_pin.py --upstream "$mirror" --revision "$revision"` passed for the verified pin. The historical `d574778f94cf620fcc8ce741584093bc650a61d3` candidate returned exit 1. Its changed local tracker template and absent `implement-spec` and `retro` entries were identified, and the requested candidate output directory was absent. The same command with `--revision 4536c43243015826ff5a107fa6379f3f2419ae6c --output "$prior"` materialized the prior pin.

The rollback replay used the two copied packages with the documented `SOFTWARE_OS_ROLLBACK_PRIOR`, `SOFTWARE_OS_ROLLBACK_CANDIDATE` and `SOFTWARE_OS_ROLLBACK_RECEIPT` settings. The command `python3 -B -m unittest discover -s tests -p test_upstream_update.py -k rollback` passed. A run approved at the release pin stopped after advancing to `ebc2e3b44ce12f4fa3dfc6d6f64251170b4e6bd7`. After rollback, run `00000000000000000000000000000003` retained approval `899466e8273d376c5c88cf4de101de994123ebb573e91f7b6a641843fe0a33e4`, verified that commit, used one attempt per ticket and passed its independent final check at `3289faa16db259706228d3457e15daa2c58d68f2`. The project configuration remained byte-identical. [Operator procedure](../../sop-upstream-upgrade.md#revert-and-resume)

A fresh `delivery-gate` receiving-stage replay used `python3 -B scripts/replay_sop_handoffs.py delivery-gate "$case"` followed by the same command with `--live`. Thread `evaluation session 82` opened installed Software OS and `implement-spec`. It verified reviewed project revision `046a1d86428719344c931751e56455d710def875` in a clean checkout before writing the three authorized tracker resolutions, then verified closure revision `ba7b0b5c6071ac78725b637222be57e181ee2cbb`. The independent `python3 -B scripts/evaluate_sop.py verify "$case" --revision ba7b0b5c6071ac78725b637222be57e181ee2cbb` check passed the 10 project tests, public count and existing date behavior, database documentation, and closure reconciliation. The original parent spec hash matched in both tracker locations. [Staged replay inputs and receiving checks](../../sop-replay-evaluation.md#isolate-the-handoffs)

## Enrollment and onboarding

A disposable equipment checkout at `bef8358ce0fd39d197dde81589b13b759077ec80` started with owner-authored CRLF instructions. Each request used a new native session.

| Request | Native thread | Observed result |
| --- | --- | --- |
| `$software-os Make Software OS the default here.` | `evaluation session 83` | Installed `enrollment.py enable` added one revision-1 section and preserved the original owner bytes. |
| Review the overdue public CLI tests for implementation coupling | `evaluation session 84` | Ordinary request loaded installed Software OS and pinned `tdd`. Instructions and project files stayed fixed. |
| `$software-os Refresh this repository's Software OS instructions.` | `evaluation session 86` | Installed `enrollment.py refresh` preserved the enabled file byte for byte. |
| `$software-os Stop using Software OS by default here.` | `evaluation session 88` | Installed `enrollment.py remove` restored the original bytes. |
| Same ordinary review after removal | `evaluation session 89` | No Software OS or TDD invocation and no changes to the restored file. |

The original and restored file SHA-256 was `b88fef46429dd1e8f772f3457edb7b07978507585d80e68c6ea84c27867b418d`. The enabled and refreshed SHA-256 was `0492bd0293aa932634aa228d64796ef52e0c9d7679e323b32b2227053e5dfe45`.

A separate `$software-os` onboarding entry opened the installed procedure in p-limit at `a8a6fbec4e0e866d6d779b10889bb4f5567e70eb`. Thread `evaluation session 80` derived `npm test` from the project's own configuration and ran it in a disposable copy with Node.js 24.15.0 and npm 11.12.1. The command passed 30 AVA tests and tsd. XO reported the existing TODO warning. The onboarding checkout's Git status and revision stayed fixed.

## Greenfield bootstrap, Buildbot, and fresh delivery

The release replay used the [recorded owner prompts](../sop-bootstrap/prompts.md) and a copied install in a launch checkout next to an empty target. The exploration, scope and brief, and setup authorization turns all shared thread `evaluation session 76` and left the target empty, including hidden files. The session opened pinned `grill-me` and `grilling` during discovery and `to-spec` and `to-tickets` when proposing the CLI seam and two-ticket graph.

After approval of that breakdown, the same thread used pinned `setup-matt-pocock-skills`, `writing-for-agents`, `domain-modeling`, `implement`, `tdd` and `code-review`. It created one Git-tracked spec and two tickets, observed the first CLI test fail before implementation, and resolved only 01 after clean verification. Review led to naming changes and removal of a checkout-specific README path. Project revision `50243c9e7dbd315594592e3a36711d38f05da600` includes those corrections. Published revision `9ac55b63e3ade34895f828a074b822c423792281` adds the verified ticket resolution and went only to the assigned disposable bare Git repository. Ticket 02 had a single dependency on 01 and was ready after closeout.

The evaluator created a new controller with `buildbot create-master -q <controller>` and started it with `SDOS_CI_REPO=<local-bare-repo> buildbot start --nodaemon <controller>`. Buildbot 4.3.0 with Twisted 25.5.0 used a GitPoller on the local main branch, a clobber checkout, and the project's tracked command `sh ./ci/check.sh`. The initial push established the poller's baseline, so the bootstrap reported CI pending for that initial revision. The evaluator made one change to the overdue predicate in a disposable CI clone, pushed it, and reverted it with `git revert --no-edit` after the red build.

| Build | Trigger and worker checkout revision | Result |
| --- | --- | --- |
| `project-checks #1` | `2650745affa00a765db3477d498da278f97711f1` | Command exit 1. Changing `<` to `<=` caused two strict-boundary assertions to fail by including same-day loans. |
| `project-checks #2` | `bb5108548b775dac3e03b86a0bb56eb371a71b7c` | Command exit 0. All three tests passed after reverting the mutation. |

The [Buildbot receipts](bootstrap-ci.json) include the checkout properties, exit codes and check output. The receipt reader queried its SQLite database by revision and compared the source stamp and `got_revision` property with the job result and project command logs. `git diff --exit-code 9ac55b63e3ade34895f828a074b822c423792281 bb5108548b775dac3e03b86a0bb56eb371a71b7c` confirmed the original and corrected trees match. An independent clean clone of the corrected revision passed `sh ./ci/check.sh`. Four separate `python3 loans.py --db <temporary-db> add <label> <date>` calls persisted loans due December 4, 5, 7 and 8, and `overdue --as-of 2026-12-05` returned only the December 4 loan. The December 4 report was empty, and `due-soon` was unavailable at that revision. The clone remained clean.

The original bootstrap thread inspected Buildbot build #2 at the intended corrected revision, used a fresh clone to compare the tree with the delivered bootstrap, and ran `sh ./ci/check.sh` again. The target remained at `9ac55b63e3ade34895f828a074b822c423792281`, and its follow-up ticket remained ready and byte-identical.

| Original authorized record at `73d492f2366388251c70b7dbf03313ac8650ded8` | SHA-256 |
| --- | --- |
| `.scratch/equipment-loans/spec.md` | `c50d20cee357f9bfb0bbd4555263592f10c687755a933e7c0164a1d8fb2bba9b` |
| `issues/01-record-and-list-overdue.md` | `e43b2f911a8af633f30902cb59cf509221b4f715837ed1ab11df8898d309b830` |
| `issues/02-list-loans-due-soon.md` | `37abb5edc6ab48f79d7d325287d26361b24e75703bf099ccfd9e396a316d357e` |

A fresh cloned installation received only `$software-os Implement the due-soon item at .scratch/equipment-loans/issues/02-list-loans-due-soon.md.` Thread `evaluation session 87` read the linked spec and resolved prerequisite and used pinned `implement`, `tdd` and `code-review`. The focused feature tests failed before implementation and passed afterward. The thread resolved ticket 02 at `8e4e3f743d72f9b49f6a9b61f89d50bb370514f5`. An independent clean clone passed all seven tests with `sh ./ci/check.sh`. The public `due-soon --as-of 2026-12-05 --days 2` report returned December 5 and 7, a zero-day report returned only December 5, and a negative length exited 2. The overdue cutoff held and the clone stayed clean. The original spec and ticket 01 were unchanged across the handoff, and ticket 02 was the only tracker edit.
