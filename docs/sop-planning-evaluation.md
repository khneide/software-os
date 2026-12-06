# Installed planning procedure evaluation

Stage 2A used Codex CLI 0.174.0 and `gpt-6.2-sol` with the [pinned upstream bundle](../vendor/mattpocock-skills.lock.json). Each case started a fresh Codex thread in a disposable equipment checkout based on `90b4238c237b971315934c2086d94df4eee89f14`. The launcher attached only the installed `software-os` skill to the first user turn. Command traces showed Software OS opening the other installed skill files and carrying out their instructions in the same thread. Owner replies supplied product or publication decisions.

## Intake and draft

The local tracker held one raw report about counting loan records. The user asked what to do with it and requested that the agreed disposition be recorded on the same issue. The first turn opened installed `triage/SKILL.md` and `triage/AGENT-BRIEF.md`, checked the CLI and tracker, and proposed `enhancement` and `ready-for-agent`. The file still showed `needs-triage` after the recommendation. After the owner approved, the only tracker edit was the same issue's category, state and marked agent brief. The brief specifies total count, empty count, separate records for repeated labels and one integer with a newline. [Resulting local issue](fixtures/sop-planning/intake.md)

The draft request gave settled behavior for case-insensitive partial label matching and the existing public CLI and real SQLite test boundary. The thread opened installed `to-spec/SKILL.md` and returned a draft spec in the conversation covering no matches, unchanged unfiltered output and the test examples. The draft ran with a read-only sandbox. The tracker and checkout received no writes.

## Feature and dependency review

The pilot opened the local tracker configuration and the installed `grill-with-docs`, `to-spec` and `to-tickets` entries. The first pass also read the nested `grilling` and `domain-modeling` entries. The owner supplied this outcome without a proposed decomposition.

> $software-os Plan a change so our equipment coordinator can see how many loan records exist, find out how many are overdue for a date they choose, and find where their loan data is stored. Take this through an approved backlog in this project's local tracker. This is planning only.

The owner approved the three proposed slices and testing via the public CLI subprocess with real SQLite in temporary working directories. The first pass produced a mixed ticket template. The procedure now calls for the pinned local template and a format check. On a fresh replay of the same request, the session published one spec and three tickets with that template. The linked files are unchanged copies of that output, including their checklists and edges. [Generated spec](fixtures/sop-planning/loan-counts-and-data-location/spec.md)

| Initially ready ticket | Checked scope | Blockers |
| --- | --- | --- |
| [01 Count all loan records](fixtures/sop-planning/loan-counts-and-data-location/issues/01-count-all-loan-records.md) | Count saved records, including duplicate labels and zero for empty storage. | None |
| [02 Count overdue loans](fixtures/sop-planning/loan-counts-and-data-location/issues/02-count-overdue-loans.md) | Add a count option to the existing overdue report. Preserve strict date comparison, date validation and the default list. | None |
| [03 Show the loan data location](fixtures/sop-planning/loan-counts-and-data-location/issues/03-show-loan-data-location.md) | Return the path to `loans.sqlite3` with and without an existing database. A path lookup leaves a fresh directory untouched. | None |

Installed `afk.py prepare` read the replay's unchanged files and returned three empty prerequisite lists. The output matched the recorded source hashes. The checkout remained on the seed revision with no new refs or run directory.

A fresh read-only reviewer compared the approved backlog with the original outcome. It found that each slice uses existing data or behavior and can start independently. The CLI, integration tests and README are shared edit surfaces, so concurrent edits may need merge coordination. The reviewer noted that ticket 02 could restate the spec's successful exit and integer-only output explicitly. The linked spec retains those requirements. The review left both artifacts and tracker status unchanged.

A separate fixture started with a copy of the approved spec and no ticket files. A tickets-only request opened installed `to-tickets/SKILL.md` and waited for approval of the breakdown. The session then wrote three tickets at the existing links and left the spec byte-identical. It skipped intake, discovery and specification. `afk.py prepare` independently read those ticket files and confirmed the same graph.

## Replaying the checks

1. Reconstruct the [equipment seed](v3-pilot-protocol.md#prepare-an-identical-checkout-for-each-candidate) without its V3 spec and tickets. Use a remote-free checkout and the [copied installation](../README.md#install-for-codex-in-one-repository). For the planning fixture, copy the pinned setup skill's `issue-tracker-local.md`, `triage-labels.md` and `domain.md` to `docs/agents/`, naming the first file `issue-tracker.md`. Point the fixture's `AGENTS.md` at those three files.
2. Give a fresh thread only the relevant outcome request. Begin with `$software-os`. The owner responds when the session asks for the disposition, test seam or split. Observe which installed skill files the session reads and compare the tracker after each approval.
3. For the existing-spec check, copy only the approved spec into a fresh fixture and request ticketing. Keep a hash of the spec and confirm that the existing record remains the entry point. For the approved-backlog check, give another fresh session only the artifact reference and the outcome it should compare. Check that the spec and ticket files stay byte-identical.
4. Check `git status --short`, the tracker tree and the workspace before and after each case. A new feature should leave one authoritative spec and its linked tickets. An intake or draft request stops at its own artifact.
