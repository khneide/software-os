# Interactive development

## Model and reasoning effort

Once the scope is clear, assess open decisions, the consequences of an error, and how directly you can verify the result. Complete the settings check and decide whether to offer advice before launching upstream procedures, making edits, running project checks, or delegating. An explicit choice to use the current settings or continue with them applies for the task. Reassess only when new evidence materially changes the scope or risk.

| Evidence about the work | Suggested starting pair |
| --- | --- |
| A failing test isolates a regression, or an existing pattern covers a bounded feature | GPT-6.2 Sol / medium |
| A settled design spans several components and requires sustained work through successive tests and revisions | GPT-6.2 Sol / xhigh |
| A system design has known requirements and several credible approaches to compare | GPT-6.2 Astra / medium |
| An open-ended design or difficult diagnosis has competing explanations, uncertain assumptions, and costly failure modes | GPT-6.2 Astra / xhigh |

Use the client’s authoritative settings for this turn if it provides them. For the Codex terminal UI, a local reader supports CLI `0.174.0`. Use `python3 -B -c 'import secrets; print("software-os-model-" + secrets.token_hex(16))'` to generate a fresh marker. In a separate tool call, run `python3 -B "<skill directory>/scripts/model_settings.py" <marker>`, substituting the absolute path in the selected installation and the literal generated marker. The reader checks the invoking thread’s record for that call and prints only `model` and `reasoning_effort`. A JSON `null` means that field is unknown. Missing access, unsupported clients or versions, and a call absent from the rollout lead to unknown settings. Project configuration and the model catalog describe defaults and available choices.

When the verified pair fits, proceed without a model discussion. Compare only verified fields. For a material mismatch, give one concise suggestion, the reason tied to the task, and a chance to switch or continue. End that turn after the suggestion so the user can respond. If the user elects to continue, carry on without repeating the recommendation for the same scope. When settings are unknown and the task evidence warrants a recommendation, name the suggested starting pair and the reason without asserting the active settings, then proceed.

## Project context and rigor

1. Confirm the target checkout and applicable repository instructions. Inspect the relevant source, callers, tests, and authoritative project docs or tracker. Record the current revision, branch or detached checkout, and existing changes before editing. Preserve unrelated work and follow local conventions.
2. Find the owning package or component. Derive setup and check commands from contributor guidance, manifests, project scripts, and the relevant CI jobs. Resolve discrepancies from the checked-out configuration. Reuse a current, applicable baseline or run the relevant pre-change checks. Record failures, missing prerequisites, and any impact on the proposed verification.
3. Establish the expected outcome and match the evidence to the risk.

| Rigor | Use when | Minimum evidence |
| --- | --- | --- |
| Lightweight | The change is local, reversible, and low-risk | Scope check, targeted validation, and a concise handback |
| Standard | The task adds behavior, fixes a bug, or changes structure | Explicit acceptance criteria or behavior invariants, applicable project tests, and diff review |
| High assurance | The task involves a public compatibility break, sensitive data, destructive changes, critical infrastructure, or broad impact | Recorded decisions and required approvals, an independent review, and project-specific security or operational validation before completion |

Bring consequential product, interface, and architecture choices to the owner when the request and repository leave them open. Investigate what can be determined locally first and continue any independent work while a decision is pending. Preserve required project gates when scope is small. If a material requirement remains uncertain, use [discovery](discovery.md).

Use the project's authoritative docs or tracker for project knowledge, decisions, and task artifacts. Reference existing records where possible. Update external trackers only when the user authorizes the update. When durable notes are needed and no project location is available within the request, keep Markdown with the local task artifacts. A concise final handback is enough for routine work with no need to resume. Keep task-specific state outside the shared skill.

## Onboarding

| Stage | Authoritative inputs | Skill or operation | Output and location | Receiving check |
| --- | --- | --- | --- | --- |
| Establish a baseline | Target checkout, project guidance, build and dependency configuration, CI, relevant code and tests | Follow project context and rigor. Trace the requested entry points and boundaries. | Project purpose, domain terms, authoritative sources, commands, results and limitations in the session or requested project record | A fresh reader can find the relevant code and run each named check from its indicated directory. Continue into the requested change or return the baseline for onboarding alone. |

## Small change

| Stage | Authoritative inputs | Skill or operation | Output and location | Receiving check |
| --- | --- | --- | --- | --- |
| Make the edit | Confirmed local correction, target file and project guidance | Apply the smallest edit, run the targeted check and inspect the diff. Use the feature, bug or refactor route if the outcome calls for it. | Local diff, targeted check and concise result in the session | Confirm the requested text or equivalent low-risk outcome, and check scope against the diff. |

## Feature

| Stage | Authoritative inputs | Skill or operation | Output and location | Receiving check |
| --- | --- | --- | --- | --- |
| Set the boundary | User goal, relevant project records and public interface | Settle consequential decisions through [discovery](discovery.md). Confirm the test seam using pinned `tdd`. Consult `codebase-design` if the interface or seam needs design. | Acceptance examples, compatibility boundaries and confirmed seam in the cited spec, task record or conversation | Match each example to the intended public outcome. Reuse an already confirmed seam. |
| Implement behavior | Accepted examples and seam, baseline and project checks | Run pinned `tdd` for the observable slice. Record limitations if test-first work is infeasible. | Local changes and focused check results in the checkout and session or task record | Verify the accepted examples and neighboring behavior using project checks. |

## Bug fix

| Stage | Authoritative inputs | Skill or operation | Output and location | Receiving check |
| --- | --- | --- | --- | --- |
| Diagnose | Report with expected and actual results, project evidence and baseline | Run pinned `diagnosing-bugs` to reproduce and establish the cause. | Reproduction command, observed symptom and cause in the session or project issue | The reproduction fails for the reported behavior. Record unavailable evidence when reproduction cannot be established. |
| Fix and verify | Reproduction, known cause, expected public behavior and agreed seam | Use `tdd` for the regression at the confirmed public seam and continue the diagnosis skill through verification and cleanup. | Local fix, regression and rerun results in the checkout and session or project issue | The original repro and available regression pass. Review neighboring behavior and record any evidence gaps. |

## Refactor

| Stage | Authoritative inputs | Skill or operation | Output and location | Receiving check |
| --- | --- | --- | --- | --- |
| Characterize | Requested structural outcome, current public interface, callers and tests | Identify invariants from project evidence and run the baseline. If needed, use `tdd` at an agreed seam for characterization. | Named invariants, commands and baseline results in the session or project record | Confirm the checks exercise the affected public behavior, including error and ordering semantics where relevant. |
| Restructure | Established invariants, structural goal and project baseline | Consult `codebase-design` for the design and seam decisions that apply. Keep edits incremental and rerun the same checks. | Refactor diff and comparable results in the checkout and session or project record | Inspect the diff and confirm the same observable results before and after. Route intended behavior changes as features or fixes. |

## Wide migration

| Stage | Authoritative inputs | Skill or operation | Output and location | Receiving check |
| --- | --- | --- | --- | --- |
| Plan migration | Agreed old and new forms, affected callers, invariants and project tracker policy | Use [feature planning](discovery.md#feature-planning) at ticketing if a migration spec exists, or at specification with the settled decisions. Use the wide-refactor guidance in pinned `to-tickets`. Confirm the breakdown and publication authority with the owner. | Expand, migrate and contract tickets with acceptance criteria and blocker links in the configured tracker or requested draft. In the local Markdown template, record comma-separated ticket numbers or titles in `Blocked by`. Put navigation links outside that field. | Expansion is ready first, each migration batch depends on expansion, and contraction depends on every migration batch. Where separate batches cannot stay green, verify the shared integration plan and final verification dependency instead. |

## Architecture assessment

| Stage | Authoritative inputs | Skill or operation | Output and location | Receiving check |
| --- | --- | --- | --- | --- |
| Survey design | User's area of interest, recent changes, glossary and ADRs | Run pinned `improve-codebase-architecture` and its design dependency. Stop at findings for an assessment-only request. Confirm scope before exploring a selected design or writing project decisions. | Evidence-linked options and benefits in the upstream report | Each option identifies the affected code and design friction. A selected design or migration can refer to the report and existing project decisions. |

## Test review

| Stage | Authoritative inputs | Skill or operation | Output and location | Receiving check |
| --- | --- | --- | --- | --- |
| Review the proposed test | Proposed test or diff, expected behavior, public interface and existing tests | Use pinned `tdd` and its installed test examples and relevant mocking guidance. Consult `codebase-design` for a disputed seam. Ask about any behavior the project evidence leaves unclear. | Findings and rationale in the conversation or requested review location | Each finding explains what behavior the assertion catches or misses. Stop at review and preserve the proposed change. |

Use the [installed upstream procedure](discovery.md#run-an-installed-upstream-stage) for each skill above and below. Preserve the authorized outcome and stopping point when using its guidance.

## Code review

| Stage | Authoritative inputs | Skill or operation | Output and location | Receiving check |
| --- | --- | --- | --- | --- |
| Review the change | Requested diff and scope, governing repository standards and linked issue or spec | Run pinned `code-review` when requested or when the scope or project calls for independent review. Use the local acceptance record when there is no tracker spec. | Findings against standards and requested behavior in the session or authorized review destination | Match findings to the reviewed diff and requirements. A review-only request ends with findings. An implementation request addresses applicable findings and reruns affected checks. |

Give both reviewers the full reporting direction from the [communication standard](../SKILL.md#communication) with their upstream briefs. Keep the Standards and Spec findings separate in the report. Each material finding names the affected location, the relevant rule or requirement, and the consequence that warrants action.

## Verification and handback

| Stage | Authoritative inputs | Skill or operation | Output and location | Receiving check |
| --- | --- | --- | --- | --- |
| Verify | Checkout with the changed files, baseline, acceptance examples or invariants and applicable gates | Review the full diff and run the project checks. Distinguish baseline failures, introduced failures and checks that could not run. Recheck any correction. | Exact commands, working directories and outcomes in the session or project record | Compare results against the acceptance criteria and baseline. Keep incomplete or missing evidence visible. |
| Return or hand off | Authoritative task references, project Git state, scoped diff, decisions, checks and remaining work | Keep a proportionate session summary for routine completion. For interrupted work or a requested fresh-session handoff, run pinned `handoff`, then place or reference its output at the authorized task location. | Handback links the inputs and records the scope, state, methodology and dependency revisions when known, actual commands and results, and next action. Redact sensitive data. | A fresh session can open the named inputs, reconcile Git state, repeat the relevant check and continue. |

When the reader will use a different checkout, make every project file reference relative to the receiving checkout root, including Markdown link targets and paths written in prose or code. State what the paths are relative to. Apply this rule in chat and in any handoff document. Record the exact project Git revision, identify uncommitted changes the reader needs, and say how to get any required artifacts stored outside the checkout.

For changes from an exploration brief, use its accepted example for the public behavior check. Refresh the brief or its linked status and carry the maintenance responsibility, review trigger and outcome signal into the [handback](idea-exploration.md#plan-deliver-and-review).

Follow the project's review and commit policy. Commit only when the requested workflow and project policy authorize it. Review or handoff alone supplies no authority to change code, commit, push or publish tracker updates.

## Resume

Open the supplied handoff and its authoritative task references. Check the recorded checkout, revision, existing diff and project policy against current state. Reproduce the recorded behavior or pending check where practical, then continue at the named stage under the current authority. Report any material mismatch before making an affected change.

If the handoff is an evolving or approved product brief, [receive it at its next open decision or authorized action](idea-exploration.md#receive-the-brief).
