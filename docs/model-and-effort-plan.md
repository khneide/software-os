# Model and reasoning effort in Software OS

**Implemented and evaluated · December 6, 2026.** During interactive work, Software OS recommends a different model and reasoning effort when switching would materially improve quality or reduce usage. For unattended AFK work, the owner can see and approve the exact pair before launch. Teams can optionally commit a project default to make that choice once.

Before this plan, interactive work used the session's active settings and AFK left both fields unspecified in fresh Codex processes launched with `--ignore-user-config`. The run definition now records one explicit choice for ticket workers and independent review. [Worker launcher](../skills/software-os/scripts/afk_worker.py) · [Independent review](../skills/software-os/scripts/afk_handback.py) · [AFK approval and recovery](../skills/software-os/references/afk.md)

## First milestone — establish what the CLI can prove

Target **Codex CLI 0.174.0 on macOS**, the project's tested host. Start with disposable checkouts and short probes. The deliverable for this milestone is a decision on each question below, with the CLI version, invocation or operator steps, expected result, observed result, and any limitation. Record only the settings and outcomes needed to reproduce the finding. Keep product changes, installation changes, and full ticket replays for the later milestones. [Supported environment](../README.md) · [Installed release evaluation](sop-release-evaluation.md)

### 1. Can interactive Software OS identify the active turn's model and effort?

**Evidence so far.** A shell tool in one live session matched its `CODEX_THREAD_ID` to a local session record and the latest started turn to its `turn_context`. The recorded pair was `gpt-6.2-astra / high`. All six observed turns used that pair. This establishes a candidate observation method. A controlled switch in the target CLI is the decisive test.

| Probe in the interactive CLI | Passing observation |
| --- | --- |
| Launch a disposable project with a known default. Override both values for the session. Invoke the probe from inside the turn, before substantial work. | The observed pair agrees with the operator's selection, even though the project file specifies different values. |
| Change effort alone between turns. Then change the model and select a supported effort. Leave a second thread open in the same checkout with different settings. | Each probe returns the current turn's pair in the invoking thread, including immediately after each switch. |
| Repeat with a missing thread identifier, an unreadable record, a previous turn's record, or a missing effort field. Use a disposable copy for failure cases. | Each unsupported field is reported as unknown. Another thread, a stale turn, and configured defaults never supply a substitute. |

**Decision.** Prefer a supported CLI interface if it supplies effective turn settings. If only the local session record works, document that version dependency and exercise it on CLI upgrades. Ship comparisons only for fields that pass the probes. If turn identity or freshness cannot be established, ship task-based suggestions without asserting the user's active pair. This result is independent of AFK feasibility.

### 2. Can AFK verify and enforce the pair under its actual launch settings?

Use the worker's existing isolated Codex invocation in a disposable worktree, with the same account, provider, permission settings, and `--ignore-user-config`. Use a trivial assignment with no project edits. A model shown in the interactive picker is a candidate for testing. The test of AFK execution is the isolated invocation itself. [Worker launcher](../skills/software-os/scripts/afk_worker.py) · [Codex model catalog](https://learn.chatgpt.com/docs/app-server#models)

1. Determine whether this CLI version exposes an account-specific model and effort lookup usable from AFK preparation. Compare a known supported pair, an unknown model, and an unsupported effort for a known model. Record what the lookup can distinguish from a sign-in, connectivity, or service failure. Keep ordinary plan preparation usable offline.
2. Pass a known supported model and effort explicitly to the ephemeral worker. Use settings different from the project defaults. Record the requested arguments, exit status, and any independently reported model and effort. Repeat with the unsupported pairs and check for rejection, ignored flags, silent substitution, and whether assignment work began.
3. Confirm that the independent review invocation accepts the same arguments under its read-only profile. Inspect what evidence survives ephemeral execution. Treat echoed command arguments as evidence of the request only. [Review invocation](../skills/software-os/scripts/afk_handback.py)

**Decision.** If a reliable lookup exists, use it to identify known unsupported selections before launch. If availability is knowable only when invoking Codex, validate the definition locally and handle rejection at dispatch with the original error and the approved pair. If the CLI silently substitutes a pair or ignores effort and the launcher cannot detect it, pause AFK implementation and resolve enforcement first. Report runtime confirmation only for fields the runtime independently exposes.

### 3. Can the new definition preserve existing approvals and installation requirements?

Before editing the coordinator, trace one prepared definition through approval, staged launch, retry, and resume. Identify every place the runner reconstructs a definition or checks its schema. In particular, schema 2 retains execution files, schema 1 has a separate recovery path, and the coordinator rechecks inputs during execution. Agree on the following compatibility cases using small fixtures. [Definition reader](../skills/software-os/scripts/afk.py) · [Coordinator](../skills/software-os/scripts/afk_coordinator.py) · [Recovery](../skills/software-os/scripts/afk_recovery.py)

- A project default changed **after preparation but before launch** changes the proposed pair and invalidates the old digest if that config supplied the pair.
- After a run starts, a changed or deleted project config cannot change its approved pair. Recovery still verifies the other approved inputs and execution files.
- A run already started under schema 1 or 2 resumes through its existing recovery path with its original digest. Historical receipts with no model evidence report the pair as unknown. A draft prepared under an earlier release and first launched under the new release goes through fresh preparation and approval.
- Verify the config reader on the supported Python 3.9 baseline and inside the retained execution environment. The proposed TOML example requires a parsing decision because Python 3.9 lacks standard-library `tomllib`. Prefer an already supported parser if available. Otherwise propose a small JSON config using the existing parser before adding an installation dependency. [Installation requirements](../README.md) · [Retained bundle](../skills/software-os/scripts/afk_bundle.py)

**Milestone exit.** Record the observation method and fallback for interactive work, the earliest trustworthy AFK validation point, the evidence available from dispatch, and the schema and config-format decisions. Proceed with the smallest viable slice on each path. An inconclusive result should narrow the affected feature before further investment.

The terminal UI probe established that a fresh invocation marker can tie a selected model and effort to the invoking turn in Codex CLI `0.174.0`. The AFK probes established dispatch as the trusted availability check, with requested settings recorded separately from unknown or independently reported effective settings. Schema 3 retains the execution manifest and adds the approved pair and its source. Project defaults use JSON on Python 3.9. [Interactive observation](model-and-effort-interactive-probe.md) · [AFK availability and enforcement](model-and-effort-afk-probe.md) · [Approval and recovery compatibility](model-and-effort-compatibility-probe.md)

## Interactive recommendations

Assess the request once its scope is clear and before substantial work begins. Consider what remains unknown, the consequences of a wrong decision, and how directly the result can be verified. A reproducible parser defect and an intermittent data-loss incident both enter as bug fixes. They warrant different recommendations.

These starting points apply to the models available in December 2026. OpenAI gives task-specific examples for each pair. GitHub likewise distinguishes architecture and complex debugging from implementing an already settled plan. Revisit the mappings when the model catalog or evidence from Software OS runs changes. [OpenAI model selection](https://developers.openai.com/api/docs/guides/model-selection) · [GitHub guidance on model choice and usage](https://docs.github.com/en/copilot/tutorials/optimize-ai-usage)

| Evidence about the work | Suggested starting pair |
| --- | --- |
| A failing test isolates a regression, or an existing pattern covers a bounded feature | GPT-6.2 Sol / medium |
| A settled design spans several components and requires sustained reasoning through successive tests and revisions | GPT-6.2 Sol / xhigh |
| A system design has known requirements and several credible approaches to compare | GPT-6.2 Astra / medium |
| An open-ended design or difficult diagnosis has competing explanations, uncertain assumptions, and costly failure modes | GPT-6.2 Astra / xhigh |

Read the effective model and effort when the client exposes them. Use the observation method established for the tested CLI version. The Codex model catalog describes picker options, and configuration files describe defaults that a session can override. When the active settings are unknown, offer task-specific advice where useful and describe only what Software OS can verify. [Codex App Server model catalog](https://learn.chatgpt.com/docs/app-server#models) · [Codex configuration precedence](https://learn.chatgpt.com/docs/config-file/config-basic#configuration-precedence)

Proceed quietly when the current choice fits. For a material mismatch, give the user one concise recommendation, the reason, and a chance to switch or continue. Honor an explicit choice for the task. Reassess if new evidence materially changes the work, such as a local defect turning out to involve a cross-service race.

> You’re on Astra / xhigh. The failing test isolates this to one parser branch. I’d use Sol / medium to save usage. Switch before I start, or continue here?

> You’re on Sol / low. This design needs a decision about which service owns retries, and the wrong choice could duplicate payments. I’d use Astra / medium for the design discussion.

## AFK configuration and approval

Use one pair per run for ticket workers and independent review. An optional `.software-os/config.json` file at the target checkout root supplies a project-wide AFK default. A developer can keep the file locally or commit it for teammates. This follows the project-default and per-run override patterns in Codex and Claude Code. [Codex configuration precedence](https://learn.chatgpt.com/docs/config-file/config-basic#configuration-precedence) · [Claude Code settings and precedence](https://code.claude.com/docs/en/settings)

```json
{
  "afk": {
    "model": "gpt-6.2-sol",
    "reasoning_effort": "medium"
  }
}
```

| Input during preparation | Behavior |
| --- | --- |
| The owner supplies a pair for this run | Use the override and identify it in the proposed definition. |
| The project file supplies a valid pair | Use it automatically. Show both values and the file path in the existing approval step. |
| Neither source supplies a pair | Recommend one from the selected tickets, explain why, and include it in the proposed definition. Approving the run selects that pair. Saving it for future runs is optional. |
| The selected settings are incomplete, malformed, or unavailable | Identify the field or unsupported pair at the earliest verified validation point. Request a correction or return an actionable error to a noninteractive caller. |

Bind the resolved model and effort into the existing approval digest. Pass both explicitly to every worker and review invocation, including retries. On resume, use the approved definition even if the project file has changed. If the approved pair becomes unavailable, stop and report it. Using a different pair requires an updated approval. Record the requested pair in worker and review receipts, and distinguish it from any effective settings the runtime independently reports. [Definition and approval implementation](../skills/software-os/scripts/afk.py)

## Delivery sequence after the first milestone

### 1. Deliver interactive advice through the installed skill

Add the decision guidance to the existing interactive entry. If the CLI probes establish reliable observation, add the smallest reader needed to return the current pair or unknown fields. Keep evidence gathering local to the invoking thread. Exercise an upgrade, a downgrade, an already suitable pair, unknown settings, and a user who elects to continue. Verify through an installed skill that advice arrives before substantial work and that continuing does not trigger a repeat prompt. This slice can ship independently. [Interactive procedure](../skills/software-os/references/interactive.md)

### 2. Implement AFK preparation and approval

Add the chosen project config reader and explicit run-plan fields. Resolve the pair in the target checkout using the precedence table above. With no config, the interactive skill proposes a pair from the ticket evidence and includes it in the draft. A direct noninteractive caller supplies that pair in the draft or gets an error naming the required fields. Show how the pair was selected in the preparation output. Persist the resolved values in the new definition format and include them in the existing digest. Keep draft selection and digest computation deterministic.

Test project and run overrides, partial settings, an absent file, invalid values, and a config edit between prepare and launch. Changing either approved value must invalidate the digest before dispatch. Verify that the existing scope, inputs, permission boundaries, and checks are still covered. Deliver this together with dispatch in the next slice so an approved pair is enforced from the first release. [Preparation and approval tests](../tests/test_afk.py)

### 3. Carry the approved pair through execution and recovery

Build both worker and reviewer commands from the approved definition. Cover the first attempt, a retry, each review turn, and resume through the retained entry. Record the requested pair, any independently observed fields, and the reason for a rejection in the corresponding receipts. Distinguish an unsupported pair from a transient service failure. Neither failure authorizes switching models. Include new execution files in the retained bundle if the implementation introduces them.

Verify with a worker invocation test and a reviewer invocation test, then run the recovery cases from the first milestone. Include a mid-run config edit and a resume from an older installation. Check that the installed launcher still verifies execution files and that repeated resume returns the same completed handback. [Worker tests](../tests/test_afk_worker.py) · [Review tests](../tests/test_afk_handback.py) · [Recovery tests](../tests/test_afk_recovery.py)

### 4. Verify one installed release before evaluating model quality

Update the interactive and AFK instructions with the supported CLI version, the config example that passed installation testing, and what users see when a setting is unknown or rejected. In a disposable checkout, run one bounded ticket through preparation, approval, implementation, project checks, independent review, and resume. Compare the approved definition with both roles' invocation receipts. Run the repository regression suite and record the commands and outcomes alongside the release evaluation. [Installed release evaluation](sop-release-evaluation.md#model-and-reasoning-effort-selection) · [AFK verification receipt](fixtures/sop-release/model-and-effort.json)

Once the feature works end to end, replay representative tickets to tune the recommendations. Include a localized defect, a multicomponent change with a settled design, and an ambiguous design or diagnosis. Compare quality against the same acceptance criteria, then examine usage and elapsed time per accepted change, including retries and review findings. The six recorded launches support keeping one approved pair for both roles. [Model and effort replay results](model-and-effort-quality-evaluation.md)
