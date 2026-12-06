# Discovery

Use discovery when the goal, expected behavior, affected scope, or essential decisions are unclear. For an existing project, inspect its authoritative docs, tracker, domain terms, and relevant implementation first. Resolve what the available evidence already answers.

Ask the smallest question that resolves the next consequential uncertainty. When there are viable options, explain their tradeoff and recommend one based on the available evidence. Use the project's domain language and existing decision records. Record the confirmed outcome, boundaries, acceptance examples, and remaining decisions in the project's authorized task location or local Markdown when needed to continue the work. [Upstream discovery](https://github.com/mattpocock/skills/blob/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/engineering/grill-with-docs/SKILL.md)

Once a scoped outcome for an existing repository is agreed, return to [interactive routing](../SKILL.md#interactive-development). For unrecognized work, identify the intended outcome and whether an existing route supports it. If a material decision is open or the work remains unsupported, report the decision or boundary and the evidence needed to proceed.

## New-project discovery

Establish who has the problem, how they handle it now, the outcome they need, and the assumption most worth validating. Use concrete domain examples to resolve ambiguities in the first useful slice. An exploratory request can end with a question or an agreed validation step. Leave the proposed target untouched during exploration.

Once the owner confirms the scope, synthesize it into a short project brief. Use the project's authorized docs or local Markdown as appropriate. Before project creation, keep the brief in the conversation or in an authorized task location outside the uninitialized target. Reuse the same brief when the project has a home. Capture what the next stage needs.

- Intended users, current problem, and desired outcome.
- The first demonstrable slice and what falls outside its scope.
- Observable acceptance examples, including relevant boundary cases.
- Decisions already made, assumptions to validate, and material choices still open.

When the owner asks for a technical proposal, use the brief to frame the choices and explain the tradeoffs. A request for options or a confirmed product scope leaves project creation pending. Before any scaffolding, resolve the intended destination and whether the owner requested or agreed to project creation there. An existing repository follows its own guidance unless the request establishes a separate new project. [Upstream specification](https://github.com/mattpocock/skills/blob/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/engineering/to-spec/SKILL.md)
