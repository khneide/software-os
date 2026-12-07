# Unattended communication verification

The AFK tests passed all 149 cases at Software OS `83c1581`. The GitHub fixture reported the failed candidate checks and the dependent ticket’s unmet prerequisite before the run identifiers. Resume produced the same Markdown and reused the existing review. The multi-slice fixture supplied every patch byte, gave each slice and synthesis the reporting direction, and bound each verdict to the recorded evidence. [Handback tests](../tests/test_afk_handback.py) · [Worker tests](../tests/test_afk_worker.py)

## Fresh installed worker and reviewer

Codex CLI `0.174.0` and Python `3.9.6` on macOS ran the installed Software OS adapters with `gpt-6.2-sol` and `medium` requested. The disposable equipment checkout used the approved database-location ticket and its spec. Each adapter used a separate temporary Codex profile and its normal tool sandbox. The host called the adapters directly on fixture material, with no AFK launch, resume, or integration ref. [Approved ticket](fixtures/sop-planning/loan-counts-and-data-location/issues/03-show-loan-data-location.md) · [Approved spec](fixtures/sop-planning/loan-counts-and-data-location/spec.md)

The worker returned `completed` and led with the implemented command in its final reason.

> Implemented `python3 -m equipment data-path` in `equipment.py`. It prints the absolute path to the current directory’s `loans.sqlite3` without creating it and reports the same path after `add` creates the database. Added the CLI regression test in `tests/test_equipment.py` and a usage example in `README.md`. The focused test failed before implementation and passed afterward. `sh ./ci/check.sh` passed all 7 tests, and the README example passed a separate CLI check before and after recording a loan. Edits are uncommitted.

The worker trace confirmed the focused test failed on the missing `data-path` command and passed after implementation. The full check ran seven tests successfully, and the standalone CLI check exited zero. The host verified the same approved project check on the candidate revision in a separate, clean checkout before supplying its receipt to review.

The read-only reviewer returned `passed` with an empty blocker list. Its summary opened with “Passed. Ticket 03 meets its acceptance criteria.” The rest of the summary pointed to the command implementation, the public CLI test, the README example, and the host check. The trace confirmed that the reviewer checked the delivered bytes against the integrated diff and read the host check evidence. Its final JSON echoed the exact revision, patch size, slice length and offset, and both digests. [Native responses and verification receipt](fixtures/communication-afk-receipt.json)

## Replay

1. From Software OS `83c1581`, prepare a disposable equipment checkout with `python3 -B scripts/evaluate_sop.py prepare <directory> --case single-request`. Use the scripts from that project's installed Software OS skill. Create a fixture definition for the database-location ticket with `sh ./ci/check.sh` as the project check and retain the installed bundle in the fixture directory so the worker can read the pinned TDD guidance.
2. Load the installed adapter and call `CodexAdapter.run_ticket` for the selected ticket. Check its final decision against the native tool trace and the candidate patch. Make a commit object from the candidate tree without advancing any branch. Run the approved check at that commit in a detached worktree with `CodexAdapter.run_checks`.
3. Give `CodexReviewer.review` the candidate in a separate detached worktree, the ticket and spec snapshots, and the host check receipt. Compare both final JSON responses against the observed commands, review receipts, and patch binding. The replay exercised one live review slice. The AFK tests exercised synthesis and recovery using scripted native responses. [Worker adapter](../skills/software-os/scripts/afk_worker.py) · [Review adapter](../skills/software-os/scripts/afk_handback.py)
