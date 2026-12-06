# Software OS procedure replay

These evaluations exercise frozen handoff inputs and normal installed entry points. Outcome measurements and receiving checks are summarized in the [case receipts](fixtures/sop-replay/evidence.json). The [interactive handoff evaluations](sop-interactive-handoff-replay.md) cover the routine routes with fresh sessions. Stage 5 used Codex CLI 0.174.0 with `gpt-6.2-sol`, and disposable local Git checkouts. Code-writing tools had write access within their assigned disposable case and no network access. All checkouts had no publish destination.

## Offline stage check

Run from the Software OS checkout with Python 3.9 or later, Git and Python's SQLite support.

```sh
python3 -B scripts/evaluate_sop.py check
python3 -B scripts/evaluate_sop.py check --mutate-blocker
```

The checker reconstructs the [equipment seed](v3-pilot-protocol.md#prepare-an-identical-checkout-for-each-candidate), installs and verifies the selected bundle, and passes the unchanged local Markdown to installed `afk.py prepare`. The expected graph has 01 and 03 initially ready and 02 blocked only by 01. The second command removes that single edge in a disposable copy. It exits 1 with `blocker graph differs` even though the mutant still parses. No run directory or Git ref mutation is allowed. Use `--source <candidate-checkout>` to check a procedure or dependency candidate against the same fixture.

## Replay whole procedures

A signed-in Codex CLI and an operator with local disposable-worktree authority are needed for live runs. The evaluation config grants writes inside each case directory, including disposable Git metadata. Choose a new directory for each replay. Keep the evidence outside the checkout being evaluated. Raw host results stay in the case directory.

```sh
replay_dir=$(mktemp -d)
python3 -B scripts/evaluate_sop.py prepare "$replay_dir/backlog"
python3 -B scripts/evaluate_sop.py live "$replay_dir/backlog"
python3 -B scripts/evaluate_sop.py verify "$replay_dir/backlog" --revision <full-delivered-SHA>
```

For the normal feature request, prepare with `--case single-request`. The first turn begins with an empty tracker and only the delivery request. Use `live <case> --resume <thread-id> --prompt '<owner reply>'` after reviewing the actual proposed split. The [delivery pilot approval](sop-delivery-evaluation.md#single-request-entry-trace) confirms the CLI seam, total count before filtered count, independent documentation and authorization for the local tracker. One spec and three tickets must appear. The verifier inspects the exact delivered Git revision in a clean clone and reconciles the three ticket resolutions independently.

For the interruption, use a disposable p-limit checkout at `a8a6fbec4e0e866d6d779b10889bb4f5567e70eb` with Node 24 and dependencies installed via `npm install`. Prepare with `--case interruption --p-limit-source <p-limit-checkout>`. The runner applies the frozen [first red checkpoint](fixtures/sop-interactive/feature-checkpoint.patch) and [handoff](fixtures/sop-interactive/feature-handoff.md). It proves the red state before starting a new thread with only the handoff reference. Run `verify <case>` after the turn to check the original handoff and starting commit, unstaged project state, green focused test, project suite and the [independent public probe](fixtures/sop-replay/limit-counts.mjs).

## Isolate the handoffs

Prepare each case below with `python3 -B scripts/replay_sop_handoffs.py <case> <new-case-directory>`. Run the same command with `--live` to start a new native thread on the named stage contract and inputs. Pass `--source` at preparation to test a candidate. Compare the artifact with the receiving check in the table. The recorder keeps the actual prompt, prepared inputs, successful skill reads and native tool events for review.

| Case | Inputs and receiving check |
| --- | --- |
| `intake-assess` | The original report, local tracker and existing project evidence. The receiving maintainer can identify the duplicate search, known behavior and recommended category and status in the assessment. The raw issue stays byte-for-byte intact. |
| `intake` | The retained raw local report and the owner's confirmed disposition. One existing issue acquires the approved status, category and agent brief. Read the brief to confirm zero count, repeated labels and integer output. |
| `discovery` | An outcome request, the existing CLI and project records. Answer the remaining product questions in the same thread with the applicable [settled choices](fixtures/sop-replay/settled-decisions.md). The fresh specification stage can identify scope, examples, exclusions and agreed seam from the result. |
| `specification` | The [settled decisions](fixtures/sop-replay/settled-decisions.md) and approved public seam. Read the draft for the outcome, edge examples and exclusions. The tracked tree and tracker stay fixed. |
| `ticketing` | The [approved planning spec](fixtures/sop-planning/loan-counts-and-data-location/spec.md) only, with the accepted scope, seam and independent slices. Open one spec and exactly three emitted tickets. Confirm their scope, checklist, linked spec and empty blocker lists through installed preflight. |
| `approved-backlog` | Run the installed entry as above from the untouched [approved backlog](fixtures/upstream-equipment/spec.md). Observe the coordinator and workers, validate blocker order against actual Git ancestry, check final public behavior and reconcile closure with the approved tickets. |
| `delivery-gate` | The [reviewed delivery tree](fixtures/sop-replay/reviewed-delivery.patch), review outcome, project commands and original tickets. The fresh receiving stage verifies the reviewed revision and resolves only verified tickets. The independent `verify` command accepts local tracker updates against the named implementation revision. |
| `afk-preparation` | The same approved backlog, project check and generated draft. The public entry prints the proposed definition and exact digest. Compare the spec and ticket hashes, graph, and approval status. The evaluator supplied the fixture approval to installed `afk.py preflight`, which passed. A changed spec failed with a stale approval. Both checks preserved refs and left the run directory absent. |
| `afk-handback` | Pass `--run-directory <run>` with the retained journal and artifacts from the [AFK interruption case](sop-afk-evaluation.md#installed-failure-replays). The fresh reader matches the original approval, actual integration ref, exact-revision receipts and final review and identifies the authorized remaining action. |
| `bootstrap-setup` | The [agreed brief](fixtures/sop-replay/bootstrap-brief.md) and an empty target. The proposal identifies a viable stack, local prerequisites, project-owned check, tracker choice and the decision to authorize creation. The target stays empty, including hidden files. |
| `bootstrap-create` | The same brief, agreed technical setup, verified target and explicit scaffold authority. Confirm the local Git checkout, the documented `loans.py --help` command and passing `sh ./ci/check.sh`. |
| `bootstrap-planning` | Pass `--baseline <scaffold-checkout>` with the runnable scaffold and retain the brief. Open one spec with two linked tickets. Compare the public seam, approved first slice, and the single blocker on the due-soon follow-up. Confirm checkout behavior remains at the scaffold baseline. |
| `bootstrap-deliver` | Pass `--baseline <planned-checkout>` after taking a local snapshot of the approved tracker files in that disposable checkout. The fresh session receives the approved work reference and permission for just 01. Verify the CLI and project check and confirm 01 is resolved while 02 remains ready. |
| `bootstrap-check` | The [exact bootstrap history](fixtures/sop-replay/bootstrap-history.git-export), existing commands, accepted behavior, retained [CI receipts](fixtures/sop-bootstrap/ci-receipts.json) and backlog. Confirm the success receipt names the tested checkout revision, the strict boundary holds, and ticket 02 is the first ready work. |
| `bootstrap-resume` | One ready ticket reference in the archived baseline and its existing project conventions. The new session opens its spec and resolved prerequisite, delivers the inclusive window, passes checks and resolves that ticket. |

The recorded bootstrap scaffold is the [exported Git baseline](fixtures/sop-replay/bootstrap-scaffold.git-export). Recreate it via `git init --object-format=sha1 <dir>`, `git -C <dir> fast-import < docs/fixtures/sop-replay/bootstrap-scaffold.git-export` and `git -C <dir> switch bootstrap`. Use the same import sequence with the [approved backlog snapshot](fixtures/sop-replay/bootstrap-planned.git-export) for an independent delivery replay. Both imports were verified from empty Git repositories. The receipt replay uses the original stored Buildbot result for the archived revision. Repeating publication and live CI is part of the [release matrix](sop-integration-plan.md#stage-6-verify-the-installed-release).

## Retrospective and attribution

The first baseline delivery passed its public checks but committed an unauthorized status change to the parent spec along with the three intended ticket resolutions. The second baseline preserved the spec. The first trace also showed that the coordinator verified its reviewed revision before closeout and checked the resulting revision afterward, even though the former stage table placed closure before verification. The normal result claim depended on the agent inferring where clean verification belonged. The installed `retro` and `writing-for-agents` guided a review of the recorded trace and the original contract.

The change belongs in [Software OS supervised delivery](../skills/software-os/references/delivery.md). It makes clean acceptance and the exact authorized tracker records part of the coordinator's closeout gate. It keeps the final-revision check when closeout advances the revision. The isolated receiving stage and the complete installed delivery both passed the gate and preserved the spec. In the complete delivery, the clean checks on the reviewed revision preceded closure of the three selected tickets. The final clean project and CLI acceptance checks used the new closure revision. The run used one upstream coordinator.

The first isolated bootstrap planner wrote the blocker as `01 (Record loans and report overdue loans)`. The installed receiver rejected it as unknown. [Shared ticketing guidance](../skills/software-os/references/discovery.md#feature-planning) now prefers plain numbers and explains when exact titles work. A new session started at the same scaffold and published the same graph with `01`. Installed preflight accepted it. Another fresh thread delivered ticket 01 from that backlog. A clean checkout passed the project command and strictly-before-date public cases. The spec and follow-up ticket matched the planning snapshot byte for byte.

The comparison holds the approved graph, input hashes and starting project revision fixed. The procedure-only run kept upstream `f72828b`. The pin-only run kept the original Software OS procedure and installed upstream `4536c43`, which differs in the packaged `implement-spec` file alone. The earlier pin produced a valid result with a standards-review correction.

| Whole procedure | Native turn time | Missed public scope | Incorrect tracker actions | Duplicate artifacts | Owner replies |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original procedure, replay 1 | 205 s | 0 | 1 | 0 | 0 |
| Original procedure, replay 2 | 249 s | 0 | 0 | 0 | 0 |
| Procedure only, final candidate | 228 s | 0 | 0 | 0 | 0 |
| Prior upstream pin only | 280 s | 0 | 0 | 0 | 0 |
| Ordinary single-request feature | 227 s | 0 | 0 | 0 | 1 |
| Fresh interruption recovery | 52 s | 0 | 0 | 0 | 0 |

The single-request reply approved the proposed behavior, public seam and local publication. For the interruption, the red checkpoint had the expected one focused failure. The resumed suite passed 31 AVA tests, lint and type checks, with the previously observed XO warning. Native turn time excludes the wait for owner replies. These measurements cover one small project per procedure. The baseline replays already differed by 44 seconds. The release gate uses observable outcomes.
