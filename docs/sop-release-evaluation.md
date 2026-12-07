# Installed Software OS procedure release evaluation

The Stage 6 candidate is Software OS `f630a0542319ce47e28f36ce0e276e8250b928cb` with Matt Pocock's skills at `f72828b1963140a33111a18bb3c4c64ebac305bc`. The pilots used fresh copied installations in disposable Git checkouts on macOS with Codex CLI `0.174.0`. The installed Software OS tree digest was `5f1ea63fec3269e7a2073e9e4844a10cd2315769d3d901e6bd9a6ccb1bd98f0a`. [Implementation plan](sop-integration-plan.md#stage-6-verify-the-installed-release) · [Upstream lock](../vendor/mattpocock-skills.lock.json)

## Model and reasoning effort selection

Candidate `b4ef2abcd13d72146b7e0ef8329c902e6594c922` installed as a stable project copy with Codex CLI `0.174.0` on macOS arm64 and Python `3.9.6`. The installation reported bundle digest `35e2113ff0d57acbf0b71f3789fa8e8162c3439e347cb2ca00a63fec65d7d35a` and upstream revision `f72828b1963140a33111a18bb3c4c64ebac305bc`. The interactive evaluation observed a suggested upgrade, downgrade, suitable pair, unknown settings, and an explicit choice to continue. [Interactive evidence](model-and-effort-interactive-evaluation.md) · [Installed AFK receipt](fixtures/sop-release/model-and-effort.json)

| AFK case | Observed result |
| --- | --- |
| Project-config preparation | The installed `prepare` selected `gpt-6.2-sol` with `medium` effort from `.software-os/config.json`. Changing the effort to `high` changed the digest. Launch with the previous digest failed before creating the run directory or changing Git refs or worktrees. Restoring `medium` reproduced the original digest. |
| Preparation without a project default | In a separate installed session, `$software-os` proposed Sol with medium effort for the bounded CLI ticket and its subprocess checks. It wrote both draft fields, ran installed `prepare`, showed the selection source and matching digest, and waited for approval with no run directory or Git changes. |
| Approved execution | Schema 3 bound the selected pair and source to the approval digest and retained 81 execution files. The count ticket reached `verified` on its first attempt at `777e378b82b950e538a21371a26da999cf98ee5e`. Candidate, integrated, and clean final checks passed at that revision. A separate clean checkout passed seven tests and printed `0` for an empty database and `3` for three loans with mixed dates and repeated labels. |
| Worker and reviewer | Both isolated invocations used `--model gpt-6.2-sol` and `-c 'model_reasoning_effort="medium"'`. Each receipt matched the approved pair, with both effective fields unknown. The native reviewer used a separate read-only thread and passed at the integration revision. |
| Resume | Two installed `resume` calls after removal of the project config returned the original verified summary. The journal and handback bytes and Git refs matched the post-launch records. |

The live worker and reviewer reported successful turns and usage. Their traces supplied no independent effective model or effort. The earlier native probes record the errors for unsupported selections and distinguish them from connectivity failure. [AFK capability probes](model-and-effort-afk-probe.md)

From a clean detached checkout of the same candidate, `python3 -B -m unittest discover -s tests` passed all 224 tests in 334.887 seconds. `python3 -B scripts/evaluate_sop.py check` passed the installed stage graph, and `python3 -B scripts/evaluate_sop.py check --mutate-blocker` exited 1 when the required dependency was removed. The interactive migration replay also prepared its four-ticket graph with the installed schema-3 reader.

To replay the bounded ticket, run from the documentation checkout and set `release_source` to a separate clean checkout of the tested candidate. The existing fixture prepares the project and installs the stable project bundle. The receipt supplies the single-ticket draft template.

```sh
case_dir="$(mktemp -d)/case"
python3 -B "$release_source/scripts/evaluate_sop.py" prepare "$case_dir" \
  --case approved-backlog --source "$release_source"
checkout="$case_dir/project"
skill_dir="$checkout/.agents/software-os/current/software-os"
plan="$case_dir/draft.json"
mkdir "$checkout/.software-os"
printf '%s\n' '{"afk":{"model":"gpt-6.2-sol","reasoning_effort":"medium"}}' \
  > "$checkout/.software-os/config.json"
python3 -B - "$case_dir" "$plan" <<'PY'
import json
from pathlib import Path
import sys

case = Path(sys.argv[1]).resolve()
receipt = json.loads(Path("docs/fixtures/sop-release/model-and-effort.json").read_text())
draft = {key: value.replace("$case", str(case)) if isinstance(value, str) else value
         for key, value in receipt["draft"].items()}
Path(sys.argv[2]).write_text(json.dumps(draft, indent=2) + "\n")
PY
python3 -B "$skill_dir/scripts/afk.py" prepare --checkout "$checkout" --plan "$plan"
```

After reviewing and approving the exact digest from the new proposal, run the receipt's `preflight`, `launch`, and `resume` commands with the new case path and approved digest. Compare both invocation receipts to the new definition and check the verified revision, final checks, and read-only review. Remove the project config after launch and compare the summary, journal and handback bytes, and Git refs before and after two resumes. The evaluated runs used a signed-in disposable Codex profile and retained each role's tool sandbox. [Approval and recovery procedure](../skills/software-os/references/afk.md#obtain-and-verify-approval)

## Scoped installation lifecycle

Run the repository suite and live evaluator from the Software OS checkout. Give the live evaluator a new receipt path. It tests the committed revision at `--source`, which defaults to this checkout. To replay the recorded revision, check it out in a separate clone and pass that clone as `--source`. The evaluator uses the file-backed Codex sign-in in the active profile. Supply `--auth-file` when that sign-in is in a different location. It removes its temporary profiles after each run and writes a receipt with the commands, versions, native thread and tool item IDs, paths, and observed markers. [Lifecycle evaluator](../scripts/evaluate_installation.py)

```sh
python3 -B -m unittest discover -s tests
receipt_dir="$(mktemp -d)"
python3 -B scripts/evaluate_sop.py installation "$receipt_dir/installation-lifecycle.json"
```

The evaluator creates three commits from the candidate, with distinct markers in each Software OS entry and its vendored `tdd` skill. It recomputes the TDD digest for each fixture while keeping the candidate's upstream revision and license. Public installation commands run with isolated `HOME` and `CODEX_HOME` directories. Each observation invokes plain `$software-os` in a fresh ephemeral session with read-only tools, then checks the resolver's version fields against `status --json`. The entry and pinned TDD markers must come from tool output that opened the selected files. The first repository's turns start two directories below its root.

| Scenario | First repository | Other repository |
| --- | --- | --- |
| Install global A and project B, upgrade global to C, remove project B | A → B → B → C | A → A → C → C |
| Repeat the installs and global upgrade, remove global C, then remove project B | A → B → B → B → unavailable | A → A → C → unavailable → unavailable |
| Install global A and project B, upgrade the project to C | A → B → C | A → A → A |
| Install global B and editable B, edit the source, upgrade the editable project, then detach it | B → B → edited B → edited B → B | B throughout |

The editable probe read the modified entry and reference and ran the modified script without reinstalling. Status kept the original Git revision and reported a new content SHA-256 immediately after the edits. After committing the source changes, the editable upgrade reported the new Git revision at the same installed generation and content SHA-256. Detachment preserved the source checkout. In a separate turn before project creation, the global A entry opened the pinned `grill-me` skill, returned a discovery question, and left the target directory empty.

The acceptance run used candidate `67c2e907ccafafdbff2a31a4a548833b534b6d33`, upstream `f72828b1963140a33111a18bb3c4c64ebac305bc`, and Codex CLI `0.174.0` with `gpt-6.2-sol` on macOS arm64. An initial trial returned the expected TDD marker in one turn without an identifiable file path in the tool command. The final prompt requested literal paths, and all 35 fresh sessions passed on their first observation in that run. [Lifecycle commands and native observations](fixtures/sop-release/installation-lifecycle.json)

The repository suite reported `Ran 203 tests in 327.505s` and `OK` with Python `3.9.6`. The offline release graph passed, and `check --mutate-blocker` rejected the fixture after its dependency edge was removed. The graph and historical rollback harnesses invoke the installer directly under isolated user profiles, so its sibling lifecycle module loads through the regular script entry point. [Rollback fixture](../tests/test_upstream_update.py)

## Release matrix

| Case | Observed result | Evidence and commands |
| --- | --- | --- |
| Clean package and Codex discovery | The installed skill passed validation and its files matched the release. The 55 upstream files and MIT license matched the pinned Git object. Codex found all 20 local skills once and a fresh `$tdd` turn read `mocking.md`. | [Install verification and discovery trace](fixtures/sop-release/regressions.md#installation-and-repository-tests) |
| Repository suite | `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests` passed all 68 tests. | [Regression suite receipt](fixtures/sop-release/regressions.md#installation-and-repository-tests) |
| Supervised feature from one request | The installed route planned and delivered the feature in one thread with one owner reply approving scope, test seam and tracker publication. It requested zero skill selections or procedure restarts. Final `d3576fcf060070eaf41694460b8aab6aded2c1ad` passed nine tests and clean public acceptance. | [Single-request trace, snapshot hashes, Git revisions and commands](fixtures/sop-release/supervised.md) |
| Supervised existing artifact | The approved backlog at project base `3096aa1e86b4952c3fac6b6a311755625f3309e4` entered implementation directly, with zero owner replies. Final `f22de21cb82e34ec26c7655278518f5e269d387c` passed ten tests and clean public acceptance. The three tracker resolutions preserved the parent spec. | [Approved-backlog trace, revisions and commands](fixtures/sop-release/supervised.md#final-verification) |
| Bounded AFK from that same artifact | The installed entry prepared the plan for the byte-identical spec and tickets at the same project base. After exact digest approval, the clean retry verified final `15a4bd9b2500b0c978e42fced3fda1a31caf4f4b` with nine project tests and nine independent CLI cases. Repeated resume returned the same summary and preserved journal bytes and refs. | [Approval, input hashes, Git revisions, receipts and commands](fixtures/sop-release/afk.json) |
| Enrollment | Fresh requests enabled, used, refreshed and removed enrollment. Refresh preserved the managed section byte for byte. Removal restored the owner's original instructions, and the subsequent ordinary request stopped loading the installed procedure. | [Installed enrollment and onboarding traces](fixtures/sop-release/regressions.md#enrollment-and-onboarding) |
| V2 bootstrap and CI | The target stayed empty through exploration and planning. Authorized bootstrap produced a runnable checkout and one spec with two tickets. Buildbot detected a due-date regression at `2650745affa00a765db3477d498da278f97711f1` and passed the reverted tree at `bb5108548b775dac3e03b86a0bb56eb371a71b7c`. A fresh session delivered the first ready ticket from its tracker reference. Final `8e4e3f743d72f9b49f6a9b61f89d50bb370514f5` passed seven project tests. | [Bootstrap, CI and handoff receipt](fixtures/sop-release/regressions.md#greenfield-bootstrap-buildbot-and-fresh-delivery) · [Exact-revision CI evidence](fixtures/sop-release/bootstrap-ci.json) |
| Schema-1 recovery | The `8482987` coordinator was interrupted after the first ref advance. The release resumed the original run at that commit within the original attempt budget, verified final `c8286f34813bf672acfab3f400389b43fe32855f` and repeated resume without changing artifacts or refs. | [Installed schema-1 replay, exact digest and revisions](fixtures/sop-release/regressions.md#schema-1-recovery) |
| Stage mutation, parent procedure and dependency rollback | The offline stage check accepted the frozen graph and failed when its only edge was dropped. The isolated delivery gate passed at `ba7b0b5c6071ac78725b637222be57e181ee2cbb`, and both live supervised runs passed the parent SOP. A historical pin candidate failed package and template checks. Rolling back between two real upstream pins preserved an interrupted run's approved execution bundle through final verification at `3289faa16db259706228d3457e15daa2c58d68f2`. | [Mutation, isolated gate and candidate commands](fixtures/sop-release/regressions.md#frozen-handoff-and-dependency-rollback) · [Earlier isolated stage comparison](sop-replay-evaluation.md#isolate-the-handoffs) |

The two supervised runs used stock `implement-spec` as the sole coordinator. Tickets 01 and 03 started in separate worktrees. Ticket 02 started after 01 landed. Clean public acceptance preceded tracker closeout, and the approved-backlog run checked the final tracker-only commit separately. The single-request run retained a snapshot of the original spec and three tickets before implementation. A separate installed `afk.py prepare` accepted its blocker graph. [Supervised release receipts](fixtures/sop-release/supervised.md)

Both modes accepted the unchanged spec and all three tickets from the same local Markdown backlog. The original spec SHA-256 was `aa9b9181b6f153b6810cc9ec576c3e2ad5e3242be3474215ca9ddc519cf8c2c8`. All original ticket hashes matched, with 01 and 03 ready and 02 blocked only by 01. [Original supervised inputs](fixtures/sop-release/supervised.md#requests-and-original-inputs) · [Approved AFK inputs](fixtures/sop-release/afk.json)

The first native AFK trial returned a partial handback at `d6663857ee531e0bf5518058a6a85b0b6ecd877a` with tickets 01 and 02 verified. Ticket 03 stopped when Zsh tried to write a here-document temporary file outside the worker's permitted worktree. A fresh installed assessment reconciled that state with Git and the final receipts. The retry used a separate clean install and approval with the same release, backlog, base, shell and sandbox policy. Separately, the outer managed sandbox blocked initial Codex app-server startup for live evaluation. Scoped host approval let the disposable cases start with nested case-specific permissions. [AFK trial and retry](fixtures/sop-release/afk.json) · [Supervised replay commands](fixtures/sop-release/supervised.md#replay-commands)

## AFK component decisions

Keep these guarantees for explicitly approved unattended execution. Where a proposed replacement overlaps, run the matching cases under the same approval and write boundaries before removing the local responsibility. The live pilots exercised Codex; deterministic fault tests use real Git and check commands with scripted workers and reviewers.

| Local responsibility | Guarantee needed | What stock `implement-spec` or the host supplies | Acceptance and decision |
| --- | --- | --- | --- |
| Approval and preflight | The approved scope, input bytes, pinned execution files, local destinations, checks and limits bind to one digest. Alterations must stop dispatch before a write. | Stock reads the spec, tickets and tracker and relies on the operator's Git permissions. Digest-bound scope, approved check commands and budget enforcement are unknown for stock. | **Retain.** The live proposal matched the installed CLI definition. Missing and stale digest launches failed before Git or run-directory changes. The suite covers modified execution files and rollback to a retained approval. A substitute must enforce the same digest and reject both stale inputs and altered execution files. [Approval tests](../tests/test_afk.py) · [Installed recovery test](../tests/test_afk_recovery.py) |
| Worker isolation | A ticket worker can edit its assigned worktree. Sibling and Git metadata writes are denied, and unavailable enforcement prevents dispatch. | Codex supplies the native sandbox and detached Git worktrees separate edits. Stock assigns fresh worktrees and authorizes its workers to make Git commits. Enforced sibling and Git-metadata denial under stock is unknown. | **Retain the host policy probe and worker/host split.** The native launch probe wrote inside its assigned worktree and preserved the sibling sentinel and Git metadata. The inaccessible-sandbox test prevents dispatch. A substitute must pass the same positive and denied writes and fail closed when enforcement is unavailable. [Worker tests](../tests/test_afk_worker.py) |
| Dependency scheduling | A dependent starts from a verified prerequisite SHA. Exhausted work leaves dependents blocked while ready independent work can continue within the approved budget. | Stock schedules the ready frontier and can run independent tickets in parallel. The supervised pilots proved those behaviors on the shared graph. Exact verification gates, bounded retries and the exhausted-prerequisite branch are unknown for stock. | **Retain the sequential AFK scheduler.** The live AFK run started 02 at 01's verified SHA. The deterministic suite verifies exhausted retries, a failed integrated check and runtime expiry. A substitute must pass those cases as well as the ready graph. [Coordinator tests](../tests/test_afk_coordinator.py) |
| Git integration | The host records candidates and pending updates, advances only the expected ref, and protects competing changes and the original checkout. | Git provides worktrees and conditional ref updates. Stock has an integration branch and mergers. Conditional ref and journal guarantees under stock are unknown. | **Retain the host's journal and conditional ref updates.** The live pilot records exact candidate and integrated checks. The deterministic conflict case preserved both the competing tip and candidate, with zero dependent attempts. A substitute must preserve those refs and halt when the integrated revision fails a check. [Coordinator tests](../tests/test_afk_coordinator.py) |
| Recovery | Resume after a Git advance with the original definition, deadlines and attempts. Verify the landed SHA before releasing dependents and preserve an in-flight worker or divergent ref for inspection. | At this upstream pin, a fresh stock session recovered C and A's surviving candidate and finished at `a40959977bdad18ed3400d7753d60e119149515d` after a crash. Behavior across ambiguous launches, expired budgets, concurrent resume and package rollback is unknown for stock. | **Retain durable recovery and version selection.** The release regressions exercise post-update interruption, idempotent resume, original deadline, concurrent resume, live workers and moved refs. The installed legacy and rollback replays verify the original approval, revision and attempt counts across a package switch. A substitute must pass those cases under equivalent authority. [Stock crash trial](upstream-dependency-audit.md#supervised-implementation-and-interruption) · [Recovery tests](../tests/test_afk_recovery.py) |
| Independent verification and handback | Each claim resolves to the exact integrated SHA, clean checks and an independent review. Incomplete or failed verification leaves a usable pending or partial handback. | Stock runs combined `code-review` and tracker closeout. Git can provide a clean checkout and CI can supply a receipt for a revision. Stock behavior on missing or mismatched CI, failed independent checks and structured non-success handback is unknown. | **Retain the exact-revision verification gate and handback.** The live pilot checks final SHA, clean checkout and review. The suite checks failed final commands, exact CI receipts, idempotence and blocked work. Use project-owned CI when available. A substitute must produce equivalent evidence and keep failure pending. [Handback tests](../tests/test_afk_handback.py) |

The upstream crash result establishes supervised continuation for one fixture. The earlier V3 trials exercised missing and stale approval, interrupted integration, an exhausted prerequisite, competing Git updates and failed independent final checks with installed runs. Those trials and the Stage 6 deterministic tests support the retained failure guarantees. The Stage 6 live delivery pilots establish current public-entry behavior. [Earlier installed failure replays](sop-afk-evaluation.md#installed-failure-replays) · [V3 release evaluation](v3-release-evaluation.md#installed-run-results)

## Local workflow decisions

| Responsibility | Decision and parity evidence |
| --- | --- |
| Intake, discovery, specs and breakdown | Upstream `triage`, discovery skills, `to-spec` and `to-tickets` now supply the engineering guidance. Software OS keeps the entry, approval checkpoints and handoff contracts. Local intake, draft-only planning, existing artifact and ticketing replays passed. [Planning evaluation](sop-planning-evaluation.md) |
| Whole-spec supervised delivery | Use the stock coordinator for worktree scheduling, review and tracker closeout. Software OS keeps the authorized scope, clean acceptance gate and exact-revision reconciliation. The two release pilots passed this split. [Supervised delivery procedure](../skills/software-os/references/delivery.md) · [Release receipts](fixtures/sop-release/supervised.md) |
| Routine changes and duplicated TDD materials | Route engineering steps through the applicable pinned skills and retain the local baseline, behavior, authority and verification decisions. The separate TDD copy was removed in `d1506be` after parity on installed interactive routes. A fresh copy resolved the pinned TDD skill and references for review without project edits. [Interactive parity](sop-interactive-evaluation.md#enrollment-and-behavioral-test-review) · [Handoff cases](sop-interactive-handoff-replay.md) |
| Bootstrap planning and delivery | Route these stages through the same spec, ticket and delivery procedures. Retain the local target authorization, clean scaffold, verified CI receipt and durable backlog reference. [Bootstrap parity](sop-bootstrap-evaluation.md) |
| Enrollment and bounded AFK | Retain reversible Codex enrollment and the six bounded AFK responsibilities above. |

## Supported scope and replay

The verified delivery scope is Codex with a local Markdown backlog. Supervised work can follow a project's configured hosted tracker within its authorized scope. Live hosted-tracker parity, hosted AFK importers, additional harnesses and concurrent AFK workers remain unverified or deferred. Local Git operations require host authorization for the specified refs and worktrees. Bounded AFK requires explicit approval of the exact definition before launch and runs tickets sequentially. [Delivery procedure](../skills/software-os/references/delivery.md) · [AFK procedure](../skills/software-os/references/afk.md)

Replay individual handoffs using the retained stage inputs and receiving checks. To evaluate a stage change, run the offline graph check against the candidate with `--source`, confirm the blocker mutation fails, and use a fresh candidate installation for the parent supervised SOP. Use disposable installs and the rollback fixture to verify that a run can resume with its original retained package after reverting a change to the dependency. The scheduled proposal check still requires a repository automation host. [Stage and whole-procedure commands](sop-replay-evaluation.md) · [Upgrade and rollback commands](sop-upstream-upgrade.md)

For fresh AFK handback assessment, keep the run directory and its original checkout from your own pilot. Set `run_dir` to that retained run directory and run from the Software OS checkout.

```sh
handoff_case="$(mktemp -d)/afk-handback"
python3 -B scripts/replay_sop_handoffs.py afk-handback "$handoff_case" --run-directory "$run_dir"
python3 -B scripts/replay_sop_handoffs.py afk-handback "$handoff_case" --live
```

Compare the reader's reported revision to the original checkout's integration ref and to the exact revisions in the check and review receipts. Reconcile the approved digest, verified and blocked tickets, and any remaining work against `artifacts/run.json` and `artifacts/handback.json`. Confirm that the assessment leaves refs and run artifacts intact. [AFK handback contract](../skills/software-os/references/afk.md)
