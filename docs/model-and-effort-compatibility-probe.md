# AFK approval and recovery compatibility probe

The probe used Codex CLI `0.174.0` on macOS arm64, Python `3.9.6`, and Apple Git `2.54.0`. It ran against an archive of Software OS `fc21fe599ae110107dd75d049d5950b29ab3df47` in a disposable directory. The fixtures ran real Git operations, checks, and installed launch and recovery code with scripted workers and reviewers. They establish the existing approval behavior and where the new pair must enter it. [Model and effort plan](model-and-effort-plan.md#3-can-the-new-definition-preserve-existing-approvals-and-installation-requirements)

## Approval and recovery trace

| Step | Existing behavior | Required handling for the new definition |
| --- | --- | --- |
| `prepare` and `preflight` | `afk.resolve_definition` reads the draft, snapshots the spec and tickets, resolves checks and destinations, fixes permissions, and captures execution files for schema 2. `prepare` checks for unused destinations. `afk.definition_digest` hashes canonical JSON and `verify_approval` checks the exact owner digest. | Schema 3 resolves the pair from an explicit draft or the target checkout's project config and binds the pair and its source into the same canonical definition. |
| Outer `launch` | `afk.execute` calls `afk_coordinator.stage_launch`. It reconstructs the definition, checks the digest and destinations, captures and verifies execution files, and publishes those files with the initial journal. | Re-read the project default here when the draft relies on it. A changed pair requires fresh approval before publication, Git writes, or dispatch. The published journal is the recovery boundary. |
| Retained `launch` | The outer entry executes the verified retained `afk.py` with `python3 -E -S -B`. `afk.execute` authenticates the journal through `resume_record`. `afk_coordinator.launch` takes the run lock, re-reads the journal, admits the staged schema-2 state, verifies the retained manifest and running release, and reconstructs and checks the definition before initialization. | Admit staged schema 3. Use the authenticated pair when the project supplied it. Continue checking the draft, all other approved inputs and the retained files. |
| Worker dispatch and retry | `Coordinator.run_ticket` verifies schema-2 execution files and reconstructs the definition before each attempt. `afk_worker.assignment` and `CodexAdapter.run_ticket` use schema 2 to supply pinned TDD guidance and a retained spec snapshot. | Apply these checks and guidance to schema 3. Reconstruct with the exact schema and the authenticated config-sourced pair for every attempt. Use the journal's approved pair for each actual worker and review invocation. |
| Outer and retained `resume` | `afk.resume_record` finds the journal from the draft, checks its digest, schema and paths, and requires a manifest for schema 2. If there is no run directory, it checks the digest against a freshly resolved definition and reports that no run exists. `afk.execute` selects the verified bundle for schema 2 and the current entry for schema 1. `afk_recovery.resume` repeats authentication under the run lock, verifies the bundle and running release for schema 2, and reconstructs the exact approved schema. `validate_state` separately checks journal schema 1, run identity, deadline and attempt history. | Admit schema 3 in the journal reader and select its retained entry. Keep the journal envelope at schema 1. Schemas 1 and 2 keep their original definition shapes and digest. Schema 1 uses the legacy recovery path. Schema 2 keeps delegating to the original retained entry and its original manifest. |

[Definition and entry point](../skills/software-os/scripts/afk.py) · [Coordinator](../skills/software-os/scripts/afk_coordinator.py) · [Recovery](../skills/software-os/scripts/afk_recovery.py) · [Worker](../skills/software-os/scripts/afk_worker.py) · [Bundle](../skills/software-os/scripts/afk_bundle.py)

## Compatibility and configuration decisions

- Use schema 3 for newly prepared runs. The run definition retains its execution manifest and adds the resolved model and reasoning effort with their source. An older unlaunched draft goes through normal preparation and needs fresh approval. A draft with no pair and no project default needs both fields before it can be prepared.
- Resolve a complete explicit draft pair first. Otherwise read `.software-os/config.json` in the target checkout with the existing UTF-8 JSON parser and duplicate-key rejection. Validate the field types and CLI effort vocabulary locally. Check availability for the account at dispatch. Use the project path and resolved values in the approval. A formatting-only edit can keep the same digest when the selected source and values agree.
- At initial launch, recompute the pair from the selected source and require the current digest. After the approved journal and bundle are published, reconstruct the definition from the other approved inputs plus the authenticated project-sourced values. Changes to the project config then have no effect, including removal and malformed content. A change to an explicit pair in the draft still fails approval, as does replacing a project-sourced choice with a draft override. The approved spec, tickets, checks, limits, paths, permission boundaries and execution files still have to verify.
- A started schema-1 run keeps the current reader's legacy recovery path. A started schema-2 run keeps its authenticated retained entry and can return its original handback unchanged. Treat absent evidence in historical receipts as unknown. Additional files for schema 3 can be captured in new bundles. Historical verification must continue using each approved manifest and its original requirements.

The project file can be local or committed. Use the following shape.

```json
{
  "afk": {
    "model": "gpt-6.2-sol",
    "reasoning_effort": "medium"
  }
}
```

## Probes and results

| Probe | Expected | Observed |
| --- | --- | --- |
| Check for parsers in Python and run the existing `afk.load_plan` reader from a copy of `afk.py` retained by `afk_bundle.retain`, under `-E -S -B`. Supply the JSON sample and a second JSON file with a duplicate `model` key. | The JSON pair loads, a duplicate fails, and the parser is available in the retained process without site packages. | Python `3.9.6` loaded the pair and rejected the duplicate with `Duplicate JSON field 'model'.` Neither `tomllib` nor `tomli` was available in that retained process or the baseline interpreter. The probe checked parser behavior. Schema-3 config lookup and field validation are delivery work. |
| Prepare and preflight with a stable installation, then edit approved source bytes, a limit, or a check argument in the applicable fixtures. | Repeating a valid preflight preserves its definition. Edits invalidate approval before dispatch, with no changes to refs or registered worktrees. | The installed preflight reproduced the definition; stale approval and check tests rejected the edits. The fixture also confirmed the checks were pinned without being run. |
| Stage, schedule and retry with a schema-2 fixture. Change an approved source in a separate case before the next worker. | The published journal stores the exact approved definition. Retries stay under that approval, and source drift pauses scheduling. | Staging preserved the definition and digest. The retry exhausted its original allowance, blocked dependents and integrated independent work. The source drift case paused before another worker started. Adding a sample `.software-os/config.json` before staging and deleting it after publication had no effect on the historical schema-2 definition or scheduling. |
| Interrupt immediately after publication or after an integration ref advance. Resume with the approved digest, including from an upgraded stable install. | Keep the run identity, original deadline and attempt history. Verify old execution files before running them. Refuse stale inputs and return the same completed handback on another resume. | The publication fixture resumed its initial journal. The upgrade fixture rejected a missing and a modified retained bundle, and rejected a changed spec without altering the journal or ref. Restoring those inputs resumed release A under installation B and repeated resume preserved the handback, journal and refs. |
| Recompute a historical schema-1 approval and exercise final checks on resumed schema-1 and schema-2 runs. | Historical digests remain valid and final verification requires exact receipts. | The frozen schema-1 digest matched and both recovery cases passed. |

Run the baseline tests from the archived source root.

```sh
PYTHONPATH=tests python3 -B -m unittest -v \
  test_afk.AfkPreflightTests.test_installed_preflight_pins_the_exact_pilot_and_is_read_only \
  test_afk.AfkPreflightTests.test_missing_or_stale_approval_fails_before_any_write \
  test_afk.AfkPreflightTests.test_preflight_binds_a_check_but_does_not_execute_it \
  test_afk.AfkPreflightTests.test_v3_definition_and_digest_match_pre_import_approval \
  test_afk_coordinator.CoordinatorTests.test_retry_exhaustion_blocks_dependents_but_integrates_independent_work \
  test_afk_coordinator.CoordinatorTests.test_changed_approved_source_pauses_before_the_next_worker \
  test_afk_check_receipts.CheckReceiptTests.test_resume_reuses_only_exact_final_checks_for_both_definition_schemas \
  test_afk_recovery.RecoveryTests.test_kill_after_run_publication_resumes_initial_journal \
  test_afk_recovery.RecoveryTests.test_installed_upgrade_resumes_frozen_release_and_authenticates_it_before_dispatch
```

For the parser probe, launch a small script beside `afk.py` in a disposable retained `execution/software-os/scripts/` directory with `python3 -E -S -B`. In that script, call `afk.load_plan(config_path)` on the sample and on a copy with a repeated `model` key. To reproduce the schema-2 config probe, use `test_afk_coordinator.CoordinatorTests` to create a draft and approval. Add the sample under the fixture checkout, compare `prepare` with the original definition, call `stage_launch`, delete the file, and call `launch(..., staged=True)` with the scripted adapter. The actual schema-3 mutation and dispatch tests belong in the delivery suite. [Retained bundle implementation](../skills/software-os/scripts/afk_bundle.py) · [Coordinator fixture](../tests/test_afk_coordinator.py)
