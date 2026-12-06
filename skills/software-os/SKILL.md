---
name: software-os
description: Guide interactive software development, from new-project discovery and bootstrap through ongoing changes in existing repositories. Also review proposed tests, manage optional Codex repository enrollment, and preflight explicitly requested unattended work.
---

# Software OS

## Behavioral test review

An explicit request for a review applies to that task alone. Read the bundled [TDD guide](references/tdd/guide.md) and its [test examples](references/tdd/tests.md). Inspect the proposed assertion against the project's public behavior and existing tests. Consult the guide's [mocking guidance](references/tdd/mocking.md) when relevant.

The upstream guide also refers to a separate `codebase-design` skill for interface design. For this review, identify the public interface from the project's documentation and callers. Ask the user if the expected behavior remains ambiguous. The bundled references and their [MIT license](references/tdd/LICENSE) come from Matt Pocock's `mattpocock/skills` at `f72828b1963140a33111a18bb3c4c64ebac305bc`.

## Repository enrollment for Codex

Use this procedure when the requested default is for Codex. When the user asks to make Software OS the default here, enable enrollment. A request to update its repository instructions means refresh. A request to stop using it by default means remove enrollment. For a different target agent, explain that its repository enrollment is unverified.

Read the project's existing instructions for conflicts with the requested change. From the target Git worktree, run `python3 "<skill directory>/scripts/enrollment.py" enable`, `refresh` or `remove` as requested. Resolve the script relative to this entry. It updates the worktree root's `AGENTS.md` from the bundled [enrollment text](assets/enrollment.md). Inspect the result and report which file and revision changed. The default takes effect in a fresh session.

If the helper reports edited or ambiguous instructions, show the affected text to the owner and ask how to reconcile it. Keep the current file intact. An unenrolled repository requires an enable request before it acquires a default.

## Unattended implementation preflight

Read [AFK preflight](references/afk.md) only when the owner explicitly invokes Software OS and requests AFK or unattended implementation. Repository enrollment, an ordinary implementation request, and a request to work autonomously in the current session do not authorize this route. The AFK route currently prepares and verifies a run definition and reports the result.

## Interactive development

Resolve the intended project, target location if relevant, desired outcome, and scope from the request and project guidance. The session's working directory may be a launch location for work elsewhere. Use the applicable workflow below. Honor an explicitly requested workflow within the authorized scope. For compound requests, identify the workflow for each outcome and do discovery first where it affects later work.

| Request | Workflow |
| --- | --- |
| Explore a new product idea or define a project before creating its repository | [New-project discovery and brief](references/discovery.md#new-project-discovery) |
| Propose technical setup for a defined new project, or create its agreed repository and delivery baseline | [New-project bootstrap](references/bootstrap.md) |
| Orient to an existing repository or establish a baseline | [Onboarding](references/interactive.md#onboarding) |
| Make a confirmed, localized, low-risk edit that preserves software behavior and structure, such as a documentation correction | [Small change](references/interactive.md#small-change) |
| Add or intentionally change observable behavior | [Feature](references/interactive.md#feature) |
| Correct observed behavior against an established expectation | [Bug fix](references/interactive.md#bug-fix) |
| Improve structure while preserving observable behavior | [Refactor](references/interactive.md#refactor) |
| Resolve material ambiguity or triage an unrecognized request | [Discovery](references/discovery.md) |

For development in an existing repository, read [project context and rigor](references/interactive.md#project-context-and-rigor), the selected workflow, and [verification and handback](references/interactive.md#verification-and-handback). Reuse current project context when it applies to this checkout and task. Classify a feature, bug fix, or refactor by its intended outcome even when the diff is small. If a request needs an unsupported workflow or execution mode, clarify its scope through discovery and report the boundary.
