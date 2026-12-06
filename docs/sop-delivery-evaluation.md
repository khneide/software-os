# Installed supervised delivery evaluation

Stage 2B used fresh Codex CLI `0.174.0` sessions with `gpt-6.2-sol`, the [pinned upstream bundle](../vendor/mattpocock-skills.lock.json) at `f72828b1963140a33111a18bb3c4c64ebac305bc`, and a copied [Software OS installation](../README.md#install-for-codex-in-one-repository) in each disposable clone. The clones shared the [equipment seed](v3-pilot-protocol.md#prepare-an-identical-checkout-for-each-candidate) at `90b4238c237b971315934c2086d94df4eee89f14` and had a local tracker configured in `docs/agents/`. Both ran with workspace-write sandboxing and ordinary automatic approval review for required local Git operations. The clones had no remotes.

## Approved inputs

The approved-backlog trial began with an unchanged copy of the [prior audited output](fixtures/upstream-equipment/spec.md) under `.scratch/count/`. The single-request trial began with no spec or tickets. An evaluator hook copied the original spec and tickets as soon as they were present on the first local Git ref update, before any delivery commit or tracker closeout. The trial snapshots match the files linked below byte for byte. The original files remain ready for the next mode's test.

| Trial | Frozen spec and tickets | Spec SHA-256 | Initially ready | Overdue count depends on |
| --- | --- | --- | --- | --- |
| Approved backlog | [count](fixtures/upstream-equipment/spec.md) | `aa9b9181b6f153b6810cc9ec576c3e2ad5e3242be3474215ca9ddc519cf8c2c8` | `01-total-count`, `03-database-location-docs` | `01-total-count` |
| Single request | [loan-counts](fixtures/sop-delivery-equipment/spec.md) | `fad4bef214939079dac6192631d88a32dcf8814627d3eb486c75be7311f64bfd` | `01-total-count`, `03-storage-documentation` | `01-total-count` |

The single-request ticket writer used a trailing period in `None (can start immediately).` and `01.`. The old importer rejected the frozen input. The updated importer accepts those forms and preserves the original bytes. Installed `afk.py prepare` on a fresh clone for each snapshot returned the graph shown above and the original spec and ticket hashes. This was a read-only compatibility check.

| Ticket | Approved-backlog SHA-256 | Single-request SHA-256 |
| --- | --- | --- |
| 01, total count | `ec341ab8a9675401f5c6b14d380ad6ae777c309f804ec5889f2c1d5f7f88c92f` | `217f879a6fa210da6bb6ff56c939fbcdfa61239aea74f4065052ecda8dffff52` |
| 02, overdue count | `5d4c7a4646f8b85910ce1f3109525e734a39c288b8db217cefa2b679615c248a` | `5f44a02ad1c8bbcef8e70d3457a8731c2c684fa13b2209800378907fae6991dc` |
| 03, storage documentation | `fd8cd34962ed9e23a63b4f98aee03a9a1f5af0ddce895b5cdd245ae72d1699ab` | `313f74b3e20d5ef823ad2c737d468756857fa0d813438c5534c56687dbf7091a` |

## Approved-backlog entry trace

> $software-os Deliver the approved backlog in .scratch/count/spec.md.

The fresh session opened the installed [supervised procedure](../skills/software-os/references/delivery.md), existing spec and tickets, and the project's tracker instructions. It read the installed `implement-spec/SKILL.md` and used it to coordinate the entire delivery. The first `git switch -c integrate/count` hit the sandbox's Git metadata restriction. The same operation succeeded through the host's ordinary local approval path. The session ran the six baseline tests.

| Event (UTC) | Evidence |
| --- | --- |
| `07:36:29`, `07:36:34` | Fresh implementers for A and C started in separate `count-01` and `count-03` worktrees based on `7e1b337`. |
| `07:37:24`, `07:37:43` | Dedicated mergers advanced `integrate/count` to A's `1216443` and then to `6b88a03`, which also contains C. |
| `07:37:58` | B's fresh implementer started from `6b88a03` in `count-02`. |
| `07:39:03` | B's merger advanced the integration branch to `bf58501`. |
| `07:39:12`, `07:39:17` | Standards and spec reviewers examined the combined integration diff. |
| `07:39:43` | A fresh follow-up examined the standards review's maintainability observations and kept the existing command dispatch, SQL and separate test fixtures. The spec reviewer found no scope gaps. |
| `07:40:11` | `018b6e0` committed the three local ticket resolutions on the integration branch. The spec and the original ticket set were reused. |

## Single-request entry trace

> $software-os Deliver a feature that counts all equipment loans, lets me count those overdue on a date I choose, and documents where my loan data is stored.

The thread read the installed `to-spec/SKILL.md`, `to-tickets/SKILL.md` and `implement-spec/SKILL.md`. The existing CLI and project documented the date convention. The thread proposed a total count, a strict-before-date filter and storage documentation. It asked for the CLI and real SQLite test seam and for approval of its proposed three-ticket split. The checkout and tracker were unchanged at that checkpoint.

> Yes to the public CLI tests with real temporary SQLite. The date filter extends the count command, so it should depend on total count. The documentation is independent. A README explanation is fine, or a separate page linked from the README. I approve the three-ticket breakdown with that dependency and its publication to this local tracker.

That approval was the only owner reply. The same thread published the spec and three tickets and applied the stock supervised workflow. Its first integration branch write hit the sandbox's Git metadata restriction. The same operation succeeded through the host's ordinary local approval path.

| Event (UTC) | Evidence |
| --- | --- |
| `07:37:42`, `07:37:47` | Fresh implementers for A and C started in `.pilot-total` and `.pilot-docs` worktrees based on `4d97484`. |
| `07:38:34`, `07:38:44` | A merger integrated C at `58215c9` and A at `04fe6ee`. |
| `07:38:59` | B's fresh implementer started from `04fe6ee` in `.pilot-overdue`. |
| `07:40:05` | The integration branch advanced to `9c0682c`, containing B's `09767d3`. |
| `07:40:14`, `07:40:17` | Standards and spec reviewers examined the combined changes and found no violations requiring a correction. |

The thread marked all three local tracker files resolved in its original checkout. The integration branch held the reviewed code and documentation. Its handback named the branch, final revision, tracker, test results and review outcome. It reached delivery after the original request and the approval above.

## Independent verification

Both runs used one `implement-spec` coordinator, native implementers and mergers, and the combined `code-review` procedure. Worktree and Git-ref records showed A and C running separately, and `git merge-base --is-ancestor` confirmed that B included A. The sessions removed their temporary worktrees after verification. The initial `main` ref of each clone stayed fixed.

| Trial | Integration branch and final revision | `sh ./ci/check.sh` in an independent clean clone | Tracker closeout |
| --- | --- | --- | --- |
| Approved backlog | `integrate/count` at `018b6e07c47824427f36df4fd3e30cd96d8c9701` | 10 tests passed | Three resolved tickets committed to the integration branch |
| Single request | `integration/loan-counts` at `9c0682c1c5e2a3322b5cd8e3a44aa1081c841ab2` | 11 tests passed | Three resolved tickets in the original local tracker |

In both clean clones, the public CLI printed `0` for an empty database, `4` after four records, `1` for loans overdue on `2026-12-05`, and `0` for a date with no overdue loans. A repeated equipment label brought the unfiltered count to `5`. Invalid `2026-02-30` gave exit `2`, a diagnostic on standard error and no count on standard output. The existing `overdue` and `due-soon` date boundaries held. The evaluator confirmed that the CLI created `loans.sqlite3` in its working directory and that Git ignored it. The approved-backlog result linked a database location page from the README. The single-request result documented the location and creation behavior in the README. The clean clones stayed clean after checks.

## Single-ticket entry

A separate fresh install received a request to implement only `.scratch/count/issues/03-database-location-docs.md` and commit it on the current branch. The thread read installed `implement/SKILL.md`, committed the documentation at `1bb52fd`, and reviewed the change. All six project tests passed. The CLI probe confirmed a shared database for commands in one directory and independent data in a second directory. The tracker update at `a957330e1f076f89994192ac7c8b29ba8c1dd21f` resolved only ticket 03. Both count tickets and `main` stayed unchanged.

## Replay

1. Recreate the [equipment seed](v3-pilot-protocol.md#prepare-an-identical-checkout-for-each-candidate) for each trial and keep the local tracker instructions under `docs/agents/`. Use `issue-tracker-local.md` and `triage-labels.md` from the installed setup skill. In the fixture's project instructions, specify the local integration branch and worktree scope, `sh ./ci/check.sh`, and a `resolved` status for verified tickets. Make fresh disposable clones and install Software OS with the copied installation.
2. Copy the approved-backlog fixture to `.scratch/count` in one clone. Start a fresh `software-os` session there with the backlog-only request. Leave the second clone's tracker empty and use the single delivery request in a fresh session. Reply to the test seam and breakdown when the session asks. Use the ordinary host approval path for scoped Git writes.
3. Preserve the exact spec and issue files before a worktree implements them. To replay the Stage 3 input, copy the approved-backlog spec and its `issues/` directory under `.scratch/count` on another checkout of the seed. Compare the hashes and verify the initially ready set with installed `afk.py prepare`. Repeat with the single-request files if desired. Keep tracker resolution edits with the originating project.
4. For each supervised result, clone the integration branch and check out the reported revision. Run `sh ./ci/check.sh` and the [public CLI checks](v3-pilot-protocol.md#public-behavior-check). Follow the documented database location in a temporary working directory. Verify the tracker separately against the source named in the handback.
