---
name: software-os
description: Explore new ideas and open-ended product changes, triage reports, plan and deliver multi-ticket features, bootstrap projects, and guide software changes. Also review proposed tests, manage optional Codex repository enrollment, and run explicitly approved unattended implementation.
---

# Software OS

## Communication

Use this standard in interim chat and in draft and final outputs. Match the detail to the reader's task and the depth the user requests. Keep required formats, owner-approved text, quotations, and machine-readable values intact.

- Lead with the answer, finding, or decision the reader needs. In a progress update, lead with what changed. In a ticket, lead with the behavior to deliver.
- Name the actor and action when responsibility matters. Use project terms consistently and explain unfamiliar terms on first use. Retain exact commands, identifiers, units, and errors when readers need them.
- Put each condition beside the behavior it controls. Distinguish observations, assumptions, recommendations, and open decisions. Include exceptions and uncertainty that could change the next action.
- Give the decisive reason or evidence and link to longer details. When action is needed, identify who should do what and when. A simple answer can end in one sentence.

Include this direction in every new subagent assignment, alongside the task, constraints, and required output format. Include it even when a child can see the parent's conversation.

> Lead with your result. Include only what your parent needs to decide, verify, or continue. Point to the exact evidence when it matters. Flag a blocker or uncertainty that could change the next step. On a channel that supports progress messages, interrupt the parent only for a blocker, a needed decision, or a finding that changes the plan. Pass this direction to any agent you are assigned to start.

Keep required findings and checks in the existing result fields. Reconcile child findings and give the user one answer that identifies material disagreements and remaining gaps.

## Behavioral test review

For a review of a proposed test, use the [test review procedure](references/interactive.md#test-review). This applies to the requested review only.

## Repository enrollment for Codex

Use this procedure when the requested default is for Codex. When the user asks to make Software OS the default here, enable enrollment. A request to update its repository instructions means refresh. A request to stop using it by default means remove enrollment. For a different target agent, explain that its repository enrollment is unverified.

Read the project's existing instructions for conflicts with the requested change. Use the helper from the bundle selected at session launch, even if the target worktree differs from the launch directory. From the target worktree, run `python3 "<skill directory>/scripts/enrollment.py" enable`, `refresh` or `remove` as requested, using the directory containing this entry. The helper updates the worktree root's `AGENTS.md` from the bundled [enrollment text](assets/enrollment.md). Inspect the result and report which file and revision changed. The default takes effect in a fresh session.

If the helper reports edited or ambiguous instructions, show the affected text to the owner and ask how to reconcile it. Keep the current file intact. An unenrolled repository requires an enable request before it acquires a default.

## Unattended implementation

Read [AFK implementation](references/afk.md) only when the owner explicitly invokes Software OS and requests AFK or unattended implementation. Use local Markdown, one GitHub issue, or a GitHub spec with explicitly selected child tickets. Follow the [GitHub import procedure](references/afk.md#import-github-issues) for a new GitHub-backed run. Launch or resume requires the owner's explicit approval of the exact run digest.

## GitHub connections

For a new GitHub-backed AFK run, GitHub feature planning, or a request to inspect or change a repository's connection, use [GitHub connections](references/github.md). Guide any needed setup in the current conversation and continue the original task after verifying the login and repository access.

## Interactive development

Resolve the intended project, target location if relevant, desired outcome, and scope from the request and project guidance. The working directory may be a launch location for work elsewhere. Honor an explicitly requested workflow within the authorized scope. Start at the first material decision the owner has yet to settle. For compound requests, do discovery first where it affects later work.

When the owner wants an outcome and the audience, benefit, or role of the proposed change is still open, start with idea exploration even when the product already exists. Inspect the supplied context and use a concrete ambiguity to open the conversation. Route a bounded correction directly to its applicable workflow. For a continuation from an evolving or approved product brief, [receive the brief](references/idea-exploration.md#receive-the-brief) and pick up its first open decision or authorized action. Once the scope is clear, apply the [model and reasoning effort guidance](references/interactive.md#model-and-reasoning-effort) before starting the scoped workflow.

| Request | Workflow |
| --- | --- |
| Assess or triage an incoming report or issue | [Intake](references/discovery.md#intake) |
| Plan a multi-ticket feature, write a spec, or break down an existing spec | [Feature planning](references/discovery.md#feature-planning) |
| Deliver a multi-ticket feature, implement a whole spec or approved backlog, or implement one approved ticket | [Supervised delivery](references/delivery.md) |
| Explore a new product idea or define a project before creating its repository | [New-project discovery and brief](references/discovery.md#new-project-discovery) |
| Explore an open-ended change to an existing product | [Idea exploration](references/idea-exploration.md) |
| Propose technical setup for a defined new project, or create its agreed repository and delivery baseline | [New-project bootstrap](references/bootstrap.md) |
| Orient to an existing repository or establish a baseline | [Onboarding](references/interactive.md#onboarding) |
| Make a confirmed, localized, low-risk edit that preserves software behavior and structure, such as a documentation correction | [Small change](references/interactive.md#small-change) |
| Add or intentionally change observable behavior | [Feature](references/interactive.md#feature) |
| Correct observed behavior against an established expectation | [Bug fix](references/interactive.md#bug-fix) |
| Improve structure while preserving observable behavior | [Refactor](references/interactive.md#refactor) |
| Plan a wide mechanical migration across callers | [Wide migration](references/interactive.md#wide-migration) |
| Survey the architecture for design opportunities | [Architecture assessment](references/interactive.md#architecture-assessment) |
| Review a proposed change | [Code review](references/interactive.md#code-review) |
| Hand off work to a fresh session | [Verification and handback](references/interactive.md#verification-and-handback) |
| Resume a routine change from its handoff | [Resume](references/interactive.md#resume) |
| Resolve material ambiguity in a scoped change | [Discovery](references/discovery.md) |

For a routine change in an existing repository, read [project context and rigor](references/interactive.md#project-context-and-rigor), the selected workflow, and [verification and handback](references/interactive.md#verification-and-handback). Reuse current project context when it applies to this checkout and task. Classify a feature, bug fix, or refactor by its intended outcome even when the diff is small.
