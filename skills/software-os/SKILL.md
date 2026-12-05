---
name: software-os
description: Review a proposed test against a project's public behavior and existing tests, or manage Software OS repository enrollment for Codex.
---

# Software OS

## Behavioral test review

An explicit request for a review applies to that task alone. Read the bundled [TDD guide](references/tdd/guide.md) and its [test examples](references/tdd/tests.md). Inspect the proposed assertion against the project's public behavior and existing tests. Consult the guide's [mocking guidance](references/tdd/mocking.md) when relevant.

The upstream guide also refers to a separate `codebase-design` skill for interface design. For this review, identify the public interface from the project's documentation and callers. Ask the user if the expected behavior remains ambiguous. The bundled references and their [MIT license](references/tdd/LICENSE) come from Matt Pocock's `mattpocock/skills` at `f72828b1963140a33111a18bb3c4c64ebac305bc`.

## Repository enrollment for Codex

Use this procedure when the requested default is for Codex. When the user asks to make Software OS the default here, enable enrollment. A request to update its repository instructions means refresh. A request to stop using it by default means remove enrollment. For a different target agent, explain that its repository enrollment is unverified.

Read the project's existing instructions for conflicts with the requested change. From the target Git worktree, run `python3 "<skill directory>/scripts/enrollment.py" enable`, `refresh` or `remove` as requested. Resolve the script relative to this entry. It updates the worktree root's `AGENTS.md` from the bundled [enrollment text](assets/enrollment.md). Inspect the result and report which file and revision changed. The default takes effect in a fresh session.

If the helper reports edited or ambiguous instructions, show the affected text to the owner and ask how to reconcile it. Keep the current file intact. An unenrolled repository requires an enable request before it acquires a default.

## Other development requests

For other development work, tell the user this version provides behavioral test review and Codex enrollment. Follow the project's own guidance for their task.
