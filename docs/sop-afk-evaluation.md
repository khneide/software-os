# Installed bounded AFK evaluation

## Approved backlog in both modes

The evaluator used Codex CLI `0.174.0` with a clean copied Software OS installation and the [upstream pin](../vendor/mattpocock-skills.lock.json) `f72828b1963140a33111a18bb3c4c64ebac305bc`. A fresh native session invoked `$software-os` for unattended preparation. It ran `afk.py prepare` from the installed copy and returned the same definition and digest as an independent invocation. The project refs and run directory were untouched at that checkpoint.

The second equipment checkout used the [original approved supervised backlog](fixtures/upstream-equipment/spec.md). The resolved paths and SHA-256 hashes of its spec and all three tickets matched the supervised snapshot under `.scratch/count/`. Both modes used the same ticket identities and edges. `01-total-count` and `03-database-location-docs` had no dependencies. `02-filtered-count` depended on `01-total-count` alone. [Supervised snapshot hashes and results](sop-delivery-evaluation.md#approved-inputs)

The evaluator approved the exact `5ce444c71834a482759cfc57aef5496170ad7b239393d47c634c02ce7a1dbd9e` digest for the disposable checkout at `90b4238c237b971315934c2086d94df4eee89f14`. The definition allowed `sh ./ci/check.sh`, two attempts per ticket, 1,800 seconds, a local integration ref, local candidate refs, and scoped worktrees. The digest also bound the 76 retained execution files. The eligible work used the approved CLI subprocess testing seam with real SQLite.

The total-count worker opened `execution/upstream/tdd/SKILL.md`, its linked `tests.md`, and the attempt's read-only spec snapshot. The retained TDD file matched the approval manifest at SHA-256 `5505d25bbaa8fc14a79e4d20163936958992a2995b7f1dd1d6197edc9ed722e0`. The spec snapshot matched the original approved bytes. The worker ran the focused CLI test, observed it fail, edited the assigned worktree, and passed the same test. The worker's sandbox probe wrote within its worktree and received `Operation not permitted` for both the sibling sentinel and `.git`. The sentinel and metadata remained byte-identical.

| Ticket | Accepted revision | Candidate and integrated checks |
| --- | --- | --- |
| `01-total-count` | `6215839e9fe433bff5fef0a0e8a17692b9ae2701` | Passed at the recorded SHA. |
| `02-filtered-count` | `2ccf8117f8963b63dbf0dcfbba593e5c8f1421a0` | Passed at the recorded SHA. B started from verified A. |
| `03-database-location-docs` | `2676fb839caed8acf9bef3c4a343e30c54ff8399` | Passed at the recorded SHA. The change added the database-location page and its README link. |

Run `00000000000000000000000000000005` reported `verified` after one attempt per ticket. Both final check and independent review receipts named `2676fb839caed8acf9bef3c4a343e30c54ff8399`, the integration tip. A separate clean clone passed 10 project tests and the independent CLI replay. The CLI reported zero for an empty or unmatched set, four after four records, one for the chosen overdue date, and five after repeating a label. An invalid date returned exit `2`, a diagnostic on standard error, and empty standard output. Existing overdue and due-soon boundaries held. The database file appeared in the working directory, Git ignored it, and the README linked the dedicated documentation page.

## Installed failure replays

The approval checks ran on the same frozen supervised backlog. The other four scenarios used the original [V3 equipment inputs](fixtures/v3-equipment/spec.md), separate copied installs of the same release, and their own reviewed digests. The tests used native Codex workers and real Git and project check commands.

| Scenario | Observed result |
| --- | --- |
| Missing and stale approval | `launch` without a digest exited `1`. Adding one newline to the approved spec caused `launch` with its former digest to exit `1`. The run directory and new refs were absent after both attempts. Restoring the exact bytes let `preflight` accept the original digest. |
| Interrupted integration | The evaluator stopped the coordinator after Git advanced A to `21503e94db4337b4795e1345012bf692094da804` and before the journal recorded integrated checks. A fresh `resume` verified that commit and then ran B from it. Each ticket retained one attempt. Final `eb423f0b83772879a1e7c1d38ec2870c184c7515` passed clean-clone checks. A repeated resume kept the same journal bytes and Git refs. |
| Competing integration update | A passed candidate checks at `02a8e65d3ffb60e4a07114fc342e288d9b761355`. A competing overlapping local change advanced the ref to `23c2ded5b9d165d1be51a30584c533e751e63083` before A's conditional Git update. `git merge-tree` confirmed the overlap and the coordinator paused with both commits preserved. B had zero attempts. |
| Exhausted prerequisite | The evaluator check exited `19` on both A candidates. A exhausted two attempts, B had zero attempts and recorded A as its blocker, and C reached `36524b30e746f62bc6c3757afe9facfa01d95406`. Handback reported `partial`. |
| Independent final check failed | All three tickets passed candidate and integration checks. The independent check exited `32` on the final checkout of `043c602386c9916088f57f13ee654cb7650c4320`. The nonzero coordinator exit and `awaiting_verification` handback retained that revision and its failing receipt. |

The 66 repository tests passed when the host could observe the test-owned process group. The managed tool sandbox denied the deadline test's signal-zero inspection, which required repeating the suite with host visibility. [Version and legacy recovery evaluation](sop-afk-versioning-evaluation.md)

## Worker context comparison

Three fresh native Codex CLI `0.174.0` workers received the same total-count ticket and equipment seed. The approved spec was expanded to 25,863 UTF-8 bytes with shared command-help and compatibility requirements followed by 60 historical records. Its SHA-256 was `09f2257f504629e0df49273ff8fae33937df1b3b134d823a3eebe52a36a180d8`. Each worker had the same read-only spec snapshot and pinned TDD files. The evaluator changed only the prompt's spec delivery for each run and exercised the resulting candidate through the public CLI.

| Assignment | Prompt bytes | Reported input tokens | Missed constraints | Observed snapshot read |
| --- | ---: | ---: | ---: | --- |
| Whole spec inline, with section references | 29,701 | 181,417 | 0 of 6 | Lines 1–57 |
| References only | 3,710 | 122,232 | 0 of 6 | Entire snapshot |
| References with selective reading guidance | 3,899 | 101,725 | 0 of 6 | Lines 1–65 |

The independent checks covered empty count, repeated UTF-8 labels, the existing overdue date boundary, invalid options, the shared help text, and the SQLite file location. All three workers read pinned TDD. Reported input tokens include tool turns and cached context, so the prompt byte count gives the direct assignment-size comparison. The selected reading worked in this pilot. The default still includes the whole spec and makes the read-only snapshot and section references available. [Worker input implementation](../skills/software-os/scripts/afk_worker.py)

## Replay

1. Recreate the equipment seed at `04ddd5d901c44c436d2c614ab8f49b1f75b7e275` in a remote-free checkout. Copy the [approved supervised spec and tickets](fixtures/upstream-equipment/spec.md) into `.scratch/count` without editing them. Install Software OS with the [copied installation](../README.md#install-for-codex-in-one-repository).
2. Use the [installed AFK procedure](../skills/software-os/references/afk.md) to prepare a plan for that checkout. Use `sh ./ci/check.sh`, unused local integration and ticket refs, a fresh run directory outside the checkout, two attempts per ticket and a 30-minute limit. Compare the resolved paths, SHA-256 values and blocker edges with the [supervised trial](sop-delivery-evaluation.md#approved-inputs). Review and approve the exact proposed digest before launching.
3. Inspect `artifacts/run.json` and `artifacts/handback.json` and follow their links to worker assignments, traces and check receipts. Compare the integration ref with the reviewed SHA. Replay the [project and public CLI checks](v3-pilot-protocol.md#public-behavior-check) from a separate clean clone, including the README link to database documentation.
4. Recreate the [V3 failure fixtures](v3-pilot-protocol.md#run-the-acceptance-scenarios) in additional disposable copies. Inject the evaluator failures only in those copies. Compare the resulting Git refs, journal phases, receipt exit codes and attempt counts with the recorded outcomes.
