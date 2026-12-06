# Implementation plan for Software OS procedures and upstream skills

**Status: implementation-ready.** The owner approved the recommendations and clarified that Software OS owns the standard operating procedures (SOPs). Implementation starts with item 1A in a future session. Baseline: Software OS `3360af5`, Matt Pocock’s skills 1.3.2 at `f72828b1963140a33111a18bb3c4c64ebac305bc`, and ICM conventions at `02ba5d85c7871b75c7c702a2d8da6524723d53d4`. [Dependency audit and trial results](upstream-dependency-audit.md) · [Design principles](../SOFTWARE-OS.md#4-architectural-tenets)

**Release outcome.** A user can ask Software OS to deliver a feature and follow one procedure from the current state of the project through verified delivery. A settled spec enters at ticketing. An approved backlog enters at implementation. Matt’s unmodified skills perform the engineering steps. Software OS owns their sequence, project permissions, the choice of execution mode, and the evidence that lets someone continue. The same local spec and tickets work with supervised `implement-spec` and explicitly approved bounded AFK.

## Progress and handoff

This table is the implementation tracker. On starting a row, mark it **Active**. On completing it, record the verification result and a durable evidence pointer, then mark it **Done**. A commit subject or test fixture is a usable pointer in the implementing commit. Add its SHA in the next tracker update to avoid self-referential hashes. If work stops, mark the row **Blocked** and record the failing check, retained work and next action. A fresh session reads this table, checks Git, and takes the first unfinished item whose dependencies are done. Observations in the earlier audit are baselines for comparison.

| Item | Independently verifiable outcome | Depends on | Status | Commit / verification evidence |
| --- | --- | --- | --- | --- |
| 1A | AFK can prepare Matt’s unchanged local tickets | — | Ready | — |
| 1B | One upstream revision installs and resolves reliably in Codex | — | Ready | — |
| 2A | The installed entry runs the planning SOP through a real backlog | 1B | Pending | — |
| 2B | The supervised whole-spec SOP delivers that backlog | 2A | Pending | — |
| 3A | Approved AFK runs retain their executable and skill versions across upgrades | 1A, 1B | Pending | — |
| 3B | Bounded AFK delivers the identical upstream backlog | 2B, 3A | Pending | — |
| 4A | Routine changes use the applicable upstream skills | 2B | Pending | — |
| 4B | Greenfield bootstrap hands off to the shared SOPs | 2A, 4A | Pending | — |
| 5A | Stage and whole-SOP regressions can be measured and replayed | 3B, 4A, 4B | Pending | — |
| 5B | An upstream upgrade can be proposed, tested, promoted and rolled back | 5A | Pending | — |
| 6A | An installed release passes the full compatibility and failure matrix | 5B | Pending | — |

Each row is a reviewable work item. Commit coherent, verified changes locally following repository convention. Rows 1A and 1B can proceed independently. **1A is first** because it fixes a reproduced failure through an existing public command. **3B is the first end-to-end milestone** at which a user can choose either delivery mode for the same upstream-authored inputs.

## SOPs the release must support

Each SOP has a Markdown contract naming the user’s intent, required inputs and their authoritative locations, upstream skill or local operation, owner decisions, output, and how the next stage verifies it. Keep the entry short and load just the selected procedure. Preserve project-specific tracker, glossary, ADR, review, and commit conventions. A stage should link to the spec or issue it consumes. A frozen AFK snapshot serves the approved run while the tracker remains the home of later changes. [ICM conventions at the audited revision](https://github.com/RinDig/Interpretable-Context-Methodology/blob/02ba5d85c7871b75c7c702a2d8da6524723d53d4/_core/CONVENTIONS.md)

| Starting request or artifact | Procedure | Output or decision |
| --- | --- | --- |
| Incoming report | Use existing tracker configuration or authorized `setup-matt-pocock-skills`. Run `triage` on the report, check existing work, and apply the maintainer’s decision. | One maintained issue or a link to existing work. A request for assessment ends at the recommendation. |
| Idea or multi-ticket feature | Use `grill-me` before a repo exists or `grill-with-docs` for repo-aware discovery as needed. Use `to-spec` on settled decisions and `to-tickets` for slices and blockers. | Review the test boundary, scope, and breakdown at the existing upstream checkpoints. Publish only within the authorized tracker scope. A planning-only request ends with its artifact. |
| One approved ticket or an entire supervised backlog | Use `implement` for the ticket when its commit behavior fits. For a whole spec, call stock `implement-spec` as the sole coordinator. Let it manage workers, worktrees, review and tracker closeout. | Verified project changes and the integration revision where appropriate. Request ordinary host approval for scoped Git writes when necessary. |
| Explicit bounded unattended execution | Prepare the same spec and tickets with Software OS. Show the exact definition, obtain digest approval, then launch or resume with V3. | Independently verified final revision or a partial, paused or pending handback. A ready label supplies no run authorization. |
| New project | Carry agreed discovery into the existing bootstrap procedure, confirm destination and authority, and establish the runnable baseline and its CI evidence. | A verified project plus an authoritative backlog reference ready for the same delivery SOP. |
| Small edit, bug, refactor or review | Route from the requested outcome. Keep small edits lightweight, use `diagnosing-bugs` for diagnosis, `tdd` at a public seam, and `code-review` when the scope calls for it. Use architecture assessment for a design survey and `to-tickets` for a wide migration. | Verification against the reported symptom, agreed behavior or structural invariant. Carry durable evidence only as far as the project or next stage needs. |

## Stage 1. Make the two systems compatible

**1A — Import upstream local tickets.** Start in [the AFK reader](../skills/software-os/scripts/afk.py) and [preflight tests](../tests/test_afk.py). Preserve a small, attributed real-output fixture from the audit, or regenerate one using pinned `to-spec` and `to-tickets` on the [equipment seed](v3-pilot-protocol.md). Commit a portable fixture and its provenance during implementation. The fixture must run without any audit-host temporary paths. First reproduce the public `prepare` failure on the upstream checklist. Parse the local template’s acceptance checkboxes, status and blocker references in context. Resolve numbers and titles within the selected feature to stable ticket identities. Preserve the source paths, original Markdown bytes and hashes in the run definition. Keep existing V3 headings, links and digests valid.

**Acceptance.** Call `afk.py prepare` on the unchanged upstream files and on the existing V3 fixture. Both yield A and C initially ready and B blocked only by A. Distinguish a ready label from graph readiness. Cover the upstream empty-blocker spelling, multiple blockers, ambiguous or unknown references, missing criteria, duplicate identifiers and cycles. A closed or otherwise ineligible ticket must surface for scope correction rather than being silently scheduled. Invalid input fails before dispatch or Git changes. A changed source invalidates the original approval. Check a pre-change V3 definition and digest against their original values.

**1B — Package a read-only upstream dependency.** Add a small lock manifest for the repository, commit, license, selected entry points and their referenced skills and resources. Materialize the full selected directories byte-for-byte from that commit and expose them through the supported Codex skill mechanism. Keep Software OS extensions outside those directories. Update the existing [install instructions](../README.md) for clean project installs and the development symlink. Preserve explicit invocation and enrollment. Inventory nested dependencies such as `grilling`, `domain-modeling`, `tdd`, and `code-review` by following the pinned skills’ actual references.

**Acceptance.** From a clean install without developer checkout paths, a fresh Codex session resolves one copy of each selected skill and loads a nested reference. Compare installed file contents and license with the pin. Exercise an already installed matching skill and a conflicting version. Preserve user-owned files and report the exact conflict when the required version cannot be resolved. Keep the current bundled TDD material usable until all its callers resolve the pinned copy.

## Stage 2. Ship the first complete supervised SOP

**2A — Route intent through planning.** Update the [skill entry](../skills/software-os/SKILL.md) and [discovery guidance](../skills/software-os/references/discovery.md) with the SOP contract above. Use existing artifacts to choose where to enter. Honor explicit stage-only requests and draft-only authority. Preserve the difference between tracker setup and Software OS enrollment. On hosts with explicit skill invocation, prove the supported call or handoff mechanism using a real session. Loading a local paraphrase or simply recommending a command does not demonstrate the SOP.

**Acceptance.** From an outcome-only request in a disposable project, exercise raw intake followed by a maintainer decision, and separately a new multi-ticket feature from discovery to approved tickets. Show the actual skill used, project tracker selected, agreed seam, acceptance criteria and graph. Repeat from an existing spec or approved tickets and confirm no duplicate artifacts or repeated intake. Try a feature without a supplied decomposition and have the reviewer compare the produced scope and blockers with the request. A draft-only interaction makes no external write.

**2B — Make stock `implement-spec` the whole-spec route.** Write the supervised delivery stage using the installed dependency. Keep a single-ticket entry and a direct whole-spec entry. Preserve the existing explicit AFK route. Supply the actual spec, local tracker conventions, project checks and Git authority. If the host denies a required operation, use its ordinary approval path and surface a remaining denial with the current Git state.

**Acceptance.** Starting with only the approved backlog reference, invoke the installed Software OS entry in a disposable clone. Capture the call to pinned `implement-spec`, A and C in separate worktrees where concurrency is supported, B after A lands, combined review, any review correction, ticket closeout and final revision. Replay the project checks and public CLI cases from a clean clone of that revision. Confirm no second coordinator was launched. Retain the original spec and tickets **before execution** so 3B can use identical bytes despite tracker closeout.

## Stage 3. Offer the same backlog to bounded AFK

**3A — Bind execution versions to approval and resume.** Extend the [approved definition](../skills/software-os/scripts/afk.py) and [recovery path](../skills/software-os/scripts/afk_recovery.py) with a versioned definition for new runs, including Software OS procedure/adapter identity and the resolved skill revision or content manifest. Retain access to the immutable execution bundle for the run’s lifetime. Select the compatible reader and bundle before recomputing approval or dispatching a worker. Preserve the existing schema-1 approval and journal contract for runs created before this change. Document recovery when a required bundle is unavailable.

**Acceptance.** Start a run under release A, switch the installed copy or development symlink to B, then resume with A’s recorded bundle and exact approval. A new B run binds B. Missing or altered run inputs or bundle must prevent new dispatch. Replay an existing schema-1 journal with its original digest, attempt counts, checks and refs. Exercise interruption after the Git update and a repeated resume. Use the [recovery tests](../tests/test_afk_recovery.py) and a clean install.

**3B — Verify both modes on the same input.** Route explicit bounded AFK through the existing host coordinator. Give its [worker](../skills/software-os/scripts/afk_worker.py) the pinned TDD material needed for a behavior change through its supported read-only inputs. Preserve restricted Git access, time and attempt limits, and exact-revision verification. Make spec sections and shared constraints available by reference with access to the full approved snapshot. Compare the current whole-spec assignment with selective loading on a larger spec before changing the default.

**Acceptance.** Run the installed entry against a second copy of the untouched 2B backlog. Compare source hashes, ticket identities and blocker edges across both modes. Obtain explicit approval for the AFK definition and verify its actual checks, receipts and final public behavior. Observe a worker using the pinned guidance, a successful in-worktree edit, and denied writes to a sibling and Git metadata. Record prompt size and missed constraints in the context comparison. Keep the whole-spec default if the narrower input loses required context. Repeat the [V3 failure cases](v3-release-evaluation.md), including stale approval, exhausted prerequisite, integration conflict, interrupted integration and a failed independent final check.

## Stage 4. Migrate the remaining SOPs by demonstrated parity

**4A — Move routine engineering steps upstream.** Migrate the [interactive routes](../skills/software-os/references/interactive.md) one at a time. Retain the project baseline, behavioral invariant, authorization and evidence requirements. Reuse the upstream TDD, diagnosis, design, review and handoff steps that fit the request. Route a direct test-review request through the same pinned TDD dependency. Retire each parallel instruction or duplicate TDD resource after its callers pass through the installed route.

**Acceptance.** Replay the [V1 humanize and p-limit cases](v1-release-evaluation.md) for the bug, scoped refactor, feature, fresh handoff and enrollment. Check that a low-risk edit stays lightweight, a behavior-preserving refactor passes the same before-and-after checks, and a broad migration produces the expected expand/migrate/contract dependency order. Verify project commit policy and a request for review only. No deletion of an old path until its replacement passes its case.

**4B — Connect bootstrap to the shared planning and delivery stages.** Adapt [bootstrap](../skills/software-os/references/bootstrap.md) to reuse the authoritative brief, decisions and upstream-created backlog. Keep Software OS responsible for choosing the correct target, obtaining bootstrap authority, verifying a clean checkout, and inspecting CI at the intended revision. Use the project’s existing CI runner and project-owned commands.

**Acceptance.** Repeat the [V2 greenfield evaluation](v2-release-evaluation.md). Exploration leaves the proposed target untouched. Authorized bootstrap produces a runnable project. CI catches the known regression and passes on the corrected commit. A different session starts from one backlog reference and resumes at the correct stage. Inspect the tracker for duplicate briefs or tickets.

## Stage 5. Improve the SOP and its pieces independently

**5A — Turn the trials into repeatable evaluations.** Preserve representative inputs, expected artifacts and behavioral assertions. Each case records the SOP and dependency revisions, actual skills invoked, source inputs, decisions, result and evidence. Separate fast stage checks from live installed end-to-end runs. Include an ordinary feature and an interruption. Use observable outcomes so a wording change or a different valid implementation can still pass.

Use an observed failure or unnecessary handoff to drive a retrospective. Reuse upstream `retro` where appropriate. Record the affected stage or sequence, the smallest proposed change, the case that exposed it, and the before-and-after results. Review that change in the project or Software OS repository that owns it. A verified improvement becomes part of the next version of the procedure.

**Acceptance.** Replay one changed stage against a frozen input and replay its parent SOP through the normal entry. In a disposable candidate, change one blocker or omit a required handoff field and demonstrate the appropriate check fails. Compare a change to the SOP sequence and a change to a single skill pin independently. Record missed scope, incorrect closure, duplicated work, owner interventions and elapsed time. Observe run-to-run variability before using timing as a release criterion.

**5B — Deliver the upstream update and rollback workflow.** Implement a repeatable candidate-pin check and wire it to a scheduled check on the repository’s supported automation host when available. Keep a locally runnable equivalent. A proposed update includes upstream changes, renamed skills, dependency or license changes, affected SOPs and tracker-template differences. Preserve project edits to generated configuration. Generic reproducible defects follow upstream’s contribution channel. Keep project-specific fixes in adapters or SOPs.

**Acceptance.** Exercise two known upstream revisions in a disposable upgrade. Detect a changed template or missing entry point, show the affected stage checks, and keep the last verified pin usable on failure. For a good candidate, run the affected stage checks and at least one full supervised SOP. Run the bounded failure suite if the package, approved inputs or runner changed. Revert to the prior pin and resume an already-started run. Document the actual schedule or the outstanding hosting prerequisite.

## Stage 6. Verify the installed release

**6A — Run the release matrix and publish the supported scope in the repo.** Validate the installed skill and its dependency contents, run `python3 -m unittest discover -s tests`, and repeat the supervised and AFK public-entry pilots from clean installations. Record software and project revisions, original backlog hashes, final Git revisions, actual commands, outcomes, any blocked case and the decision for each local workflow being retired. Update the README, roadmap and release evaluation to match observed behavior.

**Release acceptance.** A fresh user can enter by outcome, continue from an existing artifact, choose the appropriate coordinator, and inspect the final evidence. Both modes accept the same unchanged local backlog. Earlier enrollment, V2 bootstrap/CI and schema-1 recovery still work. Another maintainer can change one SOP stage, test the stage, run its parent procedure, and roll back the dependency. Mark the release complete only after the required evidence is present.

**Scope for later decisions.** The first release targets Codex and the local Markdown bridge already exercised in the audit. Supervised SOPs may use a project’s configured hosted tracker within its existing authority. Add a read-only GitHub or GitLab AFK importer when a project needs one, using stable issue IDs, brief comments, native blocker relationships, source versions and round-trip tests on that backend. Keep AFK concurrency and additional harnesses separate from this migration. The current plan calls for one tracked document and zero implementation work at handoff.
