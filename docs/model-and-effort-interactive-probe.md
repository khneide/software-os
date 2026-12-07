# Interactive model and effort probe

Codex CLI `0.174.0` on macOS arm64 exposed the CLI-selected model and reasoning effort in the running turn's local rollout. An invocation marker in the recorded tool call distinguished a live turn from a stale copy. Use this observation only with the tested CLI format and an exact thread and invocation match. If either field is unavailable, leave it unknown and offer task-based advice where useful. [Model and effort plan](model-and-effort-plan.md#1-can-interactive-software-os-identify-the-active-turns-model-and-effort)

## Reproduce the CLI probe

Initialize a disposable Git checkout and a separate file-backed Codex profile with an existing sign-in. Trust only that checkout in the disposable profile. Set the checkout's `.codex/config.toml` to `model = "gpt-6.2-astra"` and `model_reasoning_effort = "medium"`. Run the terminal UI with the disposable profile and the following options. The initial outer sandbox denied workspace routing discovery. The live probes used scoped host approval and retained the read-only Codex tool sandbox.

```sh
codex -C "$probe_checkout" -s read-only -a never \
  -c 'web_search="disabled"' -c features.apps=false -c features.hooks=false \
  -m gpt-6.2-sol -c 'model_reasoning_effort="low"'
```

In each measured turn, ask Codex to run a local read-only probe and return its output. Include a new marker as a literal shell argument each time. The probe takes the thread ID from `CODEX_THREAD_ID`, resolves its exact rollout under the disposable profile's `sessions` directory, and checks the first `session_meta` entry for the thread ID and CLI version. It projects only the matching `task_started` and `turn_context` metadata, model, effort, and whether the current call and its completion are present. Use `/model` and keep the new selection for the session after each switch.

| Operator action | Expected CLI pair | Observed rollout pair |
| --- | --- | --- |
| Fresh control with neither command-line override | `gpt-6.2-astra / medium` | `gpt-6.2-astra / medium` |
| Thread A with both command-line overrides | `gpt-6.2-sol / low` | `gpt-6.2-sol / low` |
| Thread A, keep Sol and select Medium in `/model` | `gpt-6.2-sol / medium` | `gpt-6.2-sol / medium` |
| Open thread B in the same checkout with the original override and leave it open | `gpt-6.2-sol / low` | `gpt-6.2-sol / low` in B |
| Thread A, select Astra and High in `/model` with B still open | `gpt-6.2-astra / high` | `gpt-6.2-astra / high` in A |
| Probe once more in A with a new literal invocation marker | `gpt-6.2-astra / high`, with the matching call already recorded | `gpt-6.2-astra / high` and one matching `custom_tool_call` during shell execution |

The first probe in A and the effort-only switch surfaced their settings in shell output during the first tool call. The first tool after the Astra switch returned only its exit code to Codex. Inspection of the retained rollout confirmed that turn's pair and first shell call and the next turn independently returned its pair and matching call during shell execution.

## Failure cases on disposable copies

Reconstruct an in-flight snapshot by copying the fixture rollout through the call with the expected marker. In the final A probe this call had a `call_id`, with its output and the turn completion still absent. Check that it is the only matching tool call, belongs to the latest unfinished `task_started` boundary, and follows a `turn_context` with that start's `turn_id`. The Python 3.9 copy checks asserted the rows below and reproduced each selected pair from its corresponding fixture snapshot.

| Change to the input | Expected | Observed |
| --- | --- | --- |
| Unset the invoking thread identifier | Both unknown | Both unknown |
| Deny reads of the copy | Both unknown | Both unknown |
| Supply only the previous turn's record, even through its still-in-flight call | Both unknown | Both unknown |
| Supply a record after the matching call and turn completed | Both unknown | Both unknown |
| Supply thread B's record for A | Both unknown | Both unknown |
| Remove only `effort` from the verified turn context | `gpt-6.2-astra / unknown` | `gpt-6.2-astra / unknown` |

## Observation contract

The shell had `CODEX_THREAD_ID` and no native turn identifier. Use a fresh probe marker in the actual tool call, then require exactly one match in the latest active turn with a verified context. Require the match in recorded call input or arguments and check for any output with the same call ID. A current turn or tool call may still be absent from a snapshot, in which case both fields are unknown. Resolve only the invoking thread's record. Use configured values for defaults and leave active settings unknown when there is no current evidence. Compare a partial result only on the observed field.

The public protocol schema generated with `codex app-server generate-json-schema --experimental` exposes model and reasoning effort on thread-start initialization. The turn objects returned by `turn/start`, `thread/read` and `thread/turns/list`, and the object in `turn/started`, have no model or effort field in this version. `model/list` describes available settings. Hook inputs can identify a model and turn but require host hook configuration and supply no documented effort. The local rollout is a CLI implementation detail. Rerun these checks on a CLI upgrade. Report the CLI-selected pair and leave independent service-side execution settings to runtime evidence. [Codex App Server](https://learn.chatgpt.com/docs/app-server) · [Codex hooks](https://learn.chatgpt.com/docs/hooks)
