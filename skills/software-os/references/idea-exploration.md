# Idea exploration

Lead an open-ended idea from the owner's intended outcome to an informed decision about what to do. Use this when the audience, benefit, or role of a proposed solution could still change the work. Carry forward stated constraints and agreed decisions. A current implementation is evidence about the situation. Start at the earliest unresolved decision that matters. For example, established intent and research can take the work straight to experience design. Honor a request to explore only, investigate a particular question, or proceed on a stated assumption. When scope is settled, use the applicable [interactive workflow](../SKILL.md#interactive-development).

## Understand intent

Read the supplied materials before asking questions. If intent is open, use the opening reply to share a concrete observation, explain why it matters, and ask the smallest question or set of related questions that lets the owner clarify the goal. Past work and early signs of friction can inform the question. The owner identifies which outcome and difficulty matter to them. For a career site, a mismatch between the site and profile can make the kind of work the owner wants and where their search gets stuck worth asking about.

For owner judgments, use pinned `grill-me` through [the installed upstream procedure](discovery.md#run-an-installed-upstream-stage), including its pinned `grilling` dependency. Give the interview the stated outcome, the evidence already read, and only the current consequential decision. Use available tools to resolve factual questions and explain material gaps.

When the first round is about intent, the interview's recommendation is what to clarify next. Ask about the owner's actual experience or preference and end the turn at the question. Hold proposals for specific deliverables, including copy or individual pieces of content, and for platform or delivery changes until evidence establishes the intended audience, the decision they face, and how the proposed solution could reach them.

Move to research when you can name an assumption whose answer could change the project. If the supplied evidence and owner decisions already resolve intent, proceed without reopening it.

## Investigate the premise

Turn the assumption into a question and identify what finding would change the recommendation. Start with relevant supplied sources. Use available research tools to find evidence close to the intended audience and the decision they make. Examine plausible alternatives and evidence that could weaken the premise.

Check how the intended audience actually receives and uses the materials when that path affects the scope recommendation. A precedent or a request for a link shows a possible path. Look for evidence of what reaches the audience, through whom, and at what point in their decision. If the available evidence leaves a consequential gap, ask the owner a targeted question about what has happened in their case. Use the answer before recommending first-release scope. Proceed with a stated assumption when the owner chooses to do so, and record what observation would change the scope.

Explain what each material source found, why it applies, and its limits. Link the evidence for the recommendation and disclose any missing evidence that affects it. When the case is weak, recommend a smaller change, a bounded experiment with a result that would change the decision, or stopping. Revisit an earlier decision when evidence undermines it. Bring the next consequential choice to the owner and advance when its prerequisites are settled.

## Define the experience

Use a concrete example of how an intended user would find and use the result. Settle what the user needs to understand or do, what the first release must provide, and what can wait. Capture an observable example with a starting point, action, and expected result to guide later verification.

Keep one evolving brief in the conversation or at the project's agreed location. Start with the goal and current uncertainty. As decisions settle, add the intended audience, current problem, evidence and its limits, agreed scope and exclusions, acceptance examples, and any assumptions or decisions still open. Record the next decision or authorized action and the sources needed to take it. For exploration only, end with the finding and the agreed next decision or validation step. Otherwise carry that brief forward.

## Receive the brief

Open the brief and the records needed for its next action. Carry forward the approved audience, experience, examples, exclusions, reasons, assumptions and constraints. Check the next open decision against current evidence and authorization. Pick up that decision in the same or a fresh session. Reopen a settled choice only when the owner changes it or new evidence materially affects it. When product scope is approved and a technical choice remains, start there without a new product interview.

## Choose the implementation path

Once the experience is defined, compare the viable ways to deliver it. Inspect the supplied implementation and authorized destinations. Use the accepted examples, owner constraints, operating effort and cost of change to recommend an option. Ask the owner to settle tradeoffs that materially change the agreed experience, ownership, cost or scope. Record the choice and rationale in the brief or link the project's existing decision record.

- In an existing checkout, find the owning component, relevant project decisions, public entry point and checks. Enter the applicable [interactive change](../SKILL.md#interactive-development) or [feature planning](discovery.md#feature-planning) route at its first missing stage. For a live CMS backed by a checkout, check which changes this checkout controls and how they reach the live site.
- For a live CMS without an identified checkout, establish where the content or behavior is edited and previewed. Use supplied snapshots for local evaluation where useful. Check who can edit, how the change reaches the public URL, and which preview or release operations the owner authorizes. Record the next step to locate the editing target if it is unknown. A saved copy can support a prototype. The live editor or publishing workflow controls the live result.
- For a new project, use the [bootstrap procedure](bootstrap.md) to settle the first slice's technical setup, target and prerequisites. Carry through existing project records when they apply.

## Plan, deliver and review

Sequence the proposed slice from its agreed examples. Record the deliverables, dependencies, project checks, preview or release destination and any approval still needed. Use the existing brief, spec, backlog or project docs for the work. An affirmative answer to a scope question records a planning decision. During exploration, carry that agreement into the recommended implementation path and release plan. A planning request ends with the actionable plan. Begin edits when the original delivery request or a later reply authorizes the work at the intended destination. Continue through the applicable implementation and verification workflow. Check current permissions for tracker updates, production access and external publication before taking those actions.

Include a concrete upkeep and outcome review arrangement in the plan before edits. Record what will age, who will maintain it, what change or date should trigger a review, and an observable signal of whether the work is helping the owner reach the original outcome. Use the owner's existing commitments or propose a proportionate review they can carry out. Schedule recurring automation only at the owner's request.

Exercise the agreed example from the intended user's entry point on the authorized destination. Before handback, update the agreed brief or its linked project status record with the checked destination, the starting point, action and observed result, the upkeep and outcome review arrangement, and the next authorized action or unresolved decision. Preserve the approved decisions and replace superseded status. If the agreed brief lives in the conversation, give that update there. Link the updated record when it is a file and link or identify the delivery evidence in the handback.
