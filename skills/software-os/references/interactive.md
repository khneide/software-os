# Interactive development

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

Read the repository's own guidance, build and dependency configuration, and CI. Trace the components relevant to the requested work. Record the project purpose, relevant entry points and boundaries, domain terms, conventions and authoritative sources, and how the project sets up and validates changes. Include each check's scope, working directory, command, and result or reason it is pending. Preserve any known limitations as part of the baseline.

Onboarding alone ends with this project record. For a change request, continue into the selected workflow once the relevant context and baseline are understood.

## Small change

Confirm the expected result, locate the smallest responsible area, and make the targeted edit. Run the corresponding check and review the diff. Apply stronger checks if the risk warrants them. If the expected result depends on a new feature, a bug fix, or unresolved intent, use the corresponding workflow.

## Feature

Write down the user-visible outcome, acceptance examples, and any compatibility constraints that affect the work. Resolve material ambiguity through [discovery](discovery.md). Reuse the existing interface and project conventions where they support the agreed behavior. For broader work, sequence testable slices so each change has an observable result.

Use the bundled [TDD guide](tdd/guide.md) and [test examples](tdd/tests.md) for public behavior and incremental red-to-green changes where feasible. The accepted contract and established project interfaces can identify the test boundary. Discuss missing or consequential interface choices with the owner. Check the acceptance examples, relevant neighboring behavior, and the diff.

## Bug fix

Identify expected behavior from the request and project evidence. Reproduce the symptom with the smallest representative input and determine its cause before making a fix. Use a focused test or project command that demonstrates the failure. Where practical, add a regression test through the public behavior and confirm that it fails for the expected reason before applying the fix. Follow the bundled [TDD guide](tdd/guide.md) and [test examples](tdd/tests.md) for the test loop. Re-run the reproduction and relevant regression checks after the change. If reproduction or a persistent regression test is infeasible, record what prevented it and what evidence is available. [Upstream bug diagnosis](https://github.com/mattpocock/skills/blob/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/engineering/diagnosing-bugs/SKILL.md)

## Refactor

Identify the structural improvement and the observable behavior that must stay stable. Establish the behavioral baseline first. If a relevant invariant lacks coverage, use the bundled [test examples](tdd/tests.md) to capture it through the public interface with a characterization test or a repeatable check. Make incremental structural edits and rerun the same checks. Inspect the diff for changes to observable behavior, including the public interface, errors, and ordering where applicable. Route any intended behavior change through the corresponding feature or bug workflow. [Upstream interface design](https://github.com/mattpocock/skills/blob/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/engineering/codebase-design/SKILL.md)

## Verification and handback

Run the relevant project checks in the target checkout. Review the full change, including new files, for both project standards and the requested behavior. Record the exact commands actually run, their working directories when needed, and their outcomes. Distinguish baseline failures, introduced failures, and checks that could not run. Investigate and correct introduced failures within scope. If required evidence is missing, describe the incomplete result and what would resolve it. [Upstream code review](https://github.com/mattpocock/skills/blob/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/engineering/code-review/SKILL.md)

Keep the handback proportional. Include the workflow, scope and outcome, decisions or assumptions that affected the work, project Git state and change location, evidence against acceptance or behavior invariants, exact checks and results, and any remaining work or next action. For work another session may resume, save this record in the project's authorized task location or local Markdown. Reference the authoritative requirements and relevant files. Record the methodology and dependency revisions when known alongside the project Git revision. Redact secrets. Reconcile the recorded state with the checkout before resuming. Return verified local changes and follow the project's convention for commits. [Upstream handoff](https://github.com/mattpocock/skills/blob/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/productivity/handoff/SKILL.md)
