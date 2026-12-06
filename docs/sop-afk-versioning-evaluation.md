# AFK execution version and recovery evaluation

## Installed bundle upgrade

The installed upgrade regression uses a disposable Git project and copied Software OS installations. Release A writes and hashes its procedure, coordinator, adapter and upstream skill files before dispatch. The test interrupts A after the first ticket advances the integration ref and before the journal records integrated checks. It replaces the installed release and gives B a different adapter and test upstream pin. B starts a separately approved run, records its own manifest and pauses at its controlled worker probe. The original run resumes through B's public entry using A's retained adapter and upstream files. Missing or modified retained files and altered source bytes fail before dispatch. After restoration, recovery verifies the existing commit, starts the dependent ticket from it and completes with one attempt per ticket. Repeated resume leaves the journal and refs stable. The test substitutes deterministic model and review responses and uses real Git updates and check commands. [Installed recovery test](../tests/test_afk_recovery.py)

## Pre-existing schema-1 journal

A clean installation made from Git revision `8482987` created the schema-1 approval and journal in a disposable checkout. The evaluator killed its coordinator after ticket A advanced the integration ref. It then removed that installation and installed the new release. It resumed with the original plan, digest and Git refs, using a deterministic adapter with the real Git and check commands.

| Observed value | Result |
| --- | --- |
| Original approval SHA-256 | `e05d07f7a6214df1029fe7b3bd94892ea49e460715d74a6712a9049117ec6f4b` |
| Original and resumed run ID | `d412c8d72782496fa8fc8878aa8ec1d9` |
| Interrupted and recovered A revision | `847c3bab18059ad8f71042072de60ffc1c89896e` |
| Recovered final integration revision | `39cef89e4a8a8e222c0cb2db083b58a961975697` |

The resumed journal kept its original definition, digest, deadline and candidate check receipt. It ran the approved check on A's existing integrated revision, then started B from A and completed all three tickets with one attempt each. A repeated resume left the journal, refs and check evidence unchanged. The schema-1 run completed without a retained execution directory.

To repeat, export `scripts`, `skills` and `vendor` from `8482987` and install into the recovery fixture. Use the recovery test harness's `after-integration` fault with the old installation's script directory and approval from its `prepare` command. Replace the skill installation, then run the same harness's `resume` twice against the original plan and digest using the new installation's script directory. Compare the pending candidate, accepted Git history and check receipts. [Recovery harness](../tests/test_afk_recovery.py) · [Operator recovery instructions](../skills/software-os/references/afk.md#launch-or-recover-an-approved-run)
