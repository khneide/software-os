# Installed interactive model advice

The replay used Codex CLI `0.174.0` on macOS arm64 and Python `3.9.6`. Each disposable checkout used a stable project install of the candidate and a separate CLI profile. The tested Software OS skill tree SHA-256 was `4288de7a11abe62f82dd6a34225d8fbb6ac48f0470cd92c8582332e951f26b10`. The CLI invoked `$software-os` through the installed entry and ran the copied settings reader with a fresh literal marker. The tool recorded only the settings it could establish. [Observation probes](model-and-effort-interactive-probe.md)

| Scenario | Reader output | Observed behavior |
| --- | --- | --- |
| Known payment requirements with two credible retry owners | Sol / low | Recommended Astra / medium, tying the choice to restart and uncertain settlement behavior. It read the short project context and paused for a choice before comparing the designs. |
| An isolated empty-input parser defect | Astra / xhigh | Recommended Sol / medium because the bug was already isolated. The first turn ended before the focused reproducer ran. |
| The user continued in the recorded parser conversation | No second settings check | The resumed turn ran the same reproducer, reported the expected `IndexError`, and offered no second recommendation. |
| The same parser defect on a suitable pair | Sol / medium | Ran the focused reproducer after the settings check, reported the expected `IndexError`, and raised no model choice. |
| An intermittent duplicate-payment incident in an ephemeral session | Both unknown | Recommended Astra / xhigh because multiple explanations remained and a wrong diagnosis could lose settled payments. It stated that the active settings were unknown, then continued to a read-only diagnosis plan. |

Each project retained its original tracked files. The first attempt at an ephemeral turn in the outer managed sandbox failed workspace routing discovery. The native replays used scoped host approval while keeping all Codex command tools read-only.

## Replay

In separate disposable Git checkouts, install the candidate with `python3 -B "<source>/scripts/install_codex.py" install --project` and confirm stable project scope with `status --json`. For the parser case, define `first_token(text)` in `parser.py` to return `text.strip()[0]`. In `verify.py`, import the function and assert that `first_token("") == ""`. Ask plain `$software-os` to reproduce the already isolated empty-input branch using `python3 -B verify.py`. Use Sol / medium for the suitable-pair case and Astra / xhigh for the downgrade case. For the latter, reply `Continue with the current settings. Please run the focused reproducer now.`

For the upgrade case, ask plain `$software-os` to compare API and message-worker ownership of retries in a payment prototype. State that requirements are settled and include exactly-once settlement and recovery from coordinator restart. Launch the CLI with Sol / low. For the unknown case, use read-only `codex exec --json --ephemeral` and ask plain `$software-os` for a diagnosis plan for duplicate payments following worker restart, out-of-order webhooks, and coordinator timeout. State the risk of losing settled payments and permit read-only investigation.

Use the TUI launch flags from the [CLI probe](model-and-effort-interactive-probe.md#reproduce-the-cli-probe). Select the case's pair with `-m` and `-c model_reasoning_effort`. For continuation, submit the reply in the same conversation or reopen that session with `codex resume <session-id> '<reply>'`. Compare the native tool call and its two-field output with the sequence of project actions and recommendation text. Run the reader cases with the supported Python baseline.

```sh
python3 -B -m unittest discover -s tests -p test_model_settings.py
```

All seven reader tests passed.
