---
name: software-os
description: Enable, refresh or remove Software OS repository guidance, or review a project's proposed behavioral test.
---

# Software OS

## Repository enrollment

When the user asks to make Software OS the default here, enable enrollment. A request to update its repository instructions means refresh. A request to stop using it by default means remove enrollment. An explicit invocation for a development task applies to that task alone.

Read the project's existing instructions for conflicts with the requested change. From the target Git worktree, run `python3 "<skill directory>/scripts/enrollment.py" enable`, `refresh` or `remove` as requested. Resolve the script relative to this entry. It updates the worktree root's `AGENTS.md` from the bundled [enrollment text](assets/enrollment.md). Inspect the result and report which file and revision changed. The default takes effect in a fresh session.

If the helper reports edited or ambiguous instructions, show the affected text to the owner and ask how to reconcile it. Keep the current file intact. An unenrolled repository requires an enable request before it acquires a default.

## Development requests

For a behavioral test review, read the bundled [TDD guide](references/tdd/guide.md) and its [test examples](references/tdd/tests.md). Inspect the proposed assertion against the project's public behavior and existing tests. Consult the guide's [mocking guidance](references/tdd/mocking.md) when relevant. These files and their [MIT license](references/tdd/LICENSE) come from Matt Pocock's `mattpocock/skills` at `f72828b1963140a33111a18bb3c4c64ebac305bc`.

For other development work, tell the user this version provides enrollment and behavioral test review. Follow the project's own guidance for their task.
