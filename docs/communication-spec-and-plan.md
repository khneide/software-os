# Clear communication in Software OS

**Implemented and verified.** [Communication release evaluation](communication-release-evaluation.md)

A reader should understand a Software OS message on the first read and have enough information to act correctly. This applies to everything Software OS writes for people, from a one-line chat reply to a feature spec. It also applies whenever an agent reports to its parent. Use one writing standard and adapt the detail to the reader's job.

## Writing standard

1. **Answer first.** Open with the answer, outcome, finding, or decision the reader needs. In a progress update, lead with what changed. In a ticket, lead with the behavior to deliver.
2. **Use concrete language.** Name the actor and action when responsibility matters. Use one project term for each concept. Keep exact commands, identifiers, units, and error messages when readers need them. Explain unfamiliar terms briefly on first use.
3. **Keep meaning intact.** Put a condition beside the behavior it controls. Distinguish observed results, assumptions, recommendations, and open decisions through the wording. Include any exception or uncertainty that could change what the reader does.
4. **Give the reader enough to act.** Include the decisive reason, example, or evidence. Put detail after the conclusion and link to lengthy evidence. If someone needs to act, identify who, what, and when. A simple answer can end after one sentence.

These choices draw on plain-language guidance for finding and using information, Google's guidance on conditional instructions, and NASA's guidance on verifiable requirements. The acceptance test is whether the reader interprets the message correctly. Sentence length and reading-grade scores cannot establish that. [ISO house style](https://www.iso.org/ISO-house-style.html) · [Google developer style guide](https://developers.google.com/style/translation) · [NASA requirements checklist, Appendix C](https://www.nasa.gov/reference/system-engineering-handbook-appendix/)

## Expected behavior

| Communication | What the reader must be able to tell |
| --- | --- |
| Chat answer, explanation, or recommendation | What the answer is and, when a choice matters, which reason favors it. A longer explanation can follow when requested or needed. |
| Question or approval request | What decision is open, what the options change, and what action the reply would authorize. Preserve required approval wording exactly. |
| Progress update | What changed, how it affects the work, and whether the reader needs to intervene. |
| Ticket and acceptance criteria | Who needs the change and what they will observe. Give each independently verifiable outcome its own criterion. Use an input and expected result where two interpretations are plausible. |
| Spec or implementation plan | What problem the work solves, the agreed behavior, boundaries, and consequential tradeoffs. Identify open decisions explicitly. Put dependent steps in execution order. |
| Review, handoff, or completion report | What was found or delivered, what evidence supports it, and what remains blocked or unverified. Include the affected location or revision when someone needs it to verify or resume. |
| Procedure or diagnostic | When the instruction applies, what to do, and how to recognize success or identify the next action after a failure. |

Use the project's required artifact structure and the detail the user requested. Apply the style to Software OS's own prose. Preserve the meaning and provenance of owner-approved text, quoted reports, machine-readable fields, and command output.

### Every new subagent gets an explicit reporting instruction

Include the following direction in the assignment itself, including assignments created by a delegated coordinator. A fresh child must have it even when it cannot see the parent's conversation.

> Lead with your result. Include only what your parent needs to decide, verify, or continue. Point to the exact evidence when it matters. Flag a blocker or uncertainty that could change the next step. On a channel that supports progress messages, interrupt the parent only for a blocker, a needed decision, or a finding that changes the plan. Pass this direction to any agent you are assigned to start.

The parent supplies the child's task, constraints, and required output format alongside this direction. The child still reports all required findings and checks. For a structured result, put the concise explanation in the existing result fields. The parent reconciles the findings, reports any material disagreement or remaining gap, and gives the user a single answer.

### One behavior, three messages

The equipment fixture counts records due strictly before the selected date. These examples use the same rule at three levels of detail. [Approved fixture spec](fixtures/sop-planning/loan-counts-and-data-location/spec.md)

| Reader's question | Example |
| --- | --- |
| User asks whether a loan due today counts | “No. A loan due December 5 first counts as overdue on December 6.” |
| Implementer needs an acceptance criterion | “Given one loan due on each of December 4, 5, and 6, running `python3 -m equipment overdue --as-of 2026-12-05 --count` prints `1`.” |
| Parent asks whether the ticket defines the cutoff | “Ticket 02 defines the cutoff. Its December 5 example counts only the December 4 loan.” The ticket reference gives the parent the evidence. [Ticket 02](fixtures/sop-planning/loan-counts-and-data-location/issues/02-count-overdue-loans.md) |

## Implementation plan

Each step produces a reviewable change. Steps 2 and 3 both depend on step 1. Step 4 evaluates the combined result.

### 1. Establish the default at the shared entry

Use Git revision `852170ae89b34546bb99fe873301af161972783c60789c649e4e4f6372450f81` as the step 4 baseline.

Add the writing standard and the child-reporting instruction near the start of the effective [Software OS skill entry](../skills/software-os/SKILL.md). Both explicit invocation and repository enrollment route there through the [Codex launcher](../scripts/codex_launcher.md). Keep the instructions short enough to load on every Software OS request. Include draft and final outputs, interim chat, and user-requested depth.

**Acceptance.** In fresh sessions, ask the same question through explicit invocation and through enrollment. Check that both answers lead with the conclusion and include the condition that changes it. Use a simple factual question as a control. It should receive a direct answer without an imposed report template.

### 2. Apply the standard to workflow outputs and delegated work

At the [upstream stage handoff](../skills/software-os/references/discovery.md), pass the writing rule to the stage and require the reporting direction in each child assignment. Exercise a stage that starts children and a [delivery coordinator](../skills/software-os/references/delivery.md) that starts further agents. Keep the pinned upstream skills intact. In the planning and delivery instructions, add only the checks specific to those artifacts, such as independent criteria and evidence for a completion claim.

**Acceptance.** Draft a spec and tickets using the equipment fixture. Check the cutoff, empty-result behavior, and independent criteria against the source. Read the actual assignments and replies from a delegated review and a nested delivery case. Each child receives the reporting direction. The parent can locate the evidence and act on every material finding without reading a transcript. Required tracker fields and blocker references still parse.

### 3. Cover unattended agents and generated reports

Apply the reporting direction to the [ticket worker assignment](../skills/software-os/scripts/afk_worker.py) and to each independent review assignment, including the final synthesis, in the [unattended handback module](../skills/software-os/scripts/afk_handback.py). Workers report the actual edits and checks in their existing outcome and reason. Reviewers return the required verdict, summary, blockers, and evidence identifiers. Use the existing final-response channel for these workers.

Inspect generated owner-facing text as well as prompts. Start with the GitHub Markdown handback. Put the outcome and any blocking reason or owner action before supporting identifiers. Source each claim from the recorded run. Preserve exact approval text, artifact links, JSON contracts, review assignment size limits, and retained-run recovery behavior.

**Acceptance.** Extend existing [worker tests](../tests/test_afk_worker.py) and [handback tests](../tests/test_afk_handback.py) at the assignment and rendered-output boundaries. Cover completed and blocked work, partial handback, and multi-slice review. A blocked run must identify what prevented completion or point directly to the recorded reason. Check the same handback after resume. Inspect one fresh worker and review response to verify how the prompts affect actual prose.

### 4. Evaluate first-read comprehension before release

Capture baseline outputs from the current installed version and candidate outputs from a fresh installation using the same inputs and model settings. Include chat, an update requesting a decision, a spec with a boundary condition, a ticket, a child finding, and a partial handoff. Use the [existing planning evaluation](sop-planning-evaluation.md) and [handoff replay](sop-interactive-handoff-replay.md) where their scenarios fit.

Before showing the outputs, write down the correct answer to one task per sample. For example, ask the reader to predict the count at the cutoff, name the decision that blocks progress, or identify the check still needed before closeout. Show versions without labels and alternate their order. Record the reader's answer, time to answer, and any clarification needed. Check facts, commands, and approval text directly against the source.

**Release decision.** Each candidate sample must support the correct action on the first read. Revise and replay any sample that hides an exception, overstates verification, drops a blocker, or requires a follow-up to identify the next action. Use the paired timings to assess speed and investigate slower answers. Report the sample size and observed results with the release evaluation.
