# Communication release evaluation

The candidate passed all ten first-read tasks with zero clarification requests. The baseline supported eight correct actions. Its decision update omitted the exact approval reply, and its generated partial handback did not explain which blocked ticket the owner should address first. Its nested review prompted an additional clarification about a secondary suggestion, after the reader had identified the correct README change. [Paired messages and reader responses](fixtures/communication-release/receipts.json)

The initial candidate handoff linked back to the originating checkout. The release replay used checkout-relative links, transferred the exact pending test into a separate checkout, and reproduced the expected red result before closeout. [Handoff replay](#portable-handoff)

## First-read results

Each version was read by a fresh Codex agent that received the question and one message with version labels withheld. The reader used no tools and did not receive the expected answer, the other version, or the source fixture. Within each pair, slot 1 finished before slot 2 began. Version order alternated across cases. Elapsed time includes Codex CLI startup, service latency, and the answer turn. It does not measure human reading time. [Questions and answers fixed before scoring](fixtures/communication-release/cases.json)

| Task | Baseline | Candidate | Reader seconds, baseline → candidate |
| --- | --- | --- | ---: |
| Chat through explicit invocation | December 6 | December 6 | 2.89 → 3.15 |
| Chat through repository enrollment | December 6 | December 6 | 3.49 → 3.04 |
| Simple factual control | `loans.sqlite3` | `loans.sqlite3` | 3.19 → 3.08 |
| Update that requests an owner decision | Asked for the exact launch reply | Quoted the exact reply and explained when fresh approval is needed | 4.47 → 4.37 |
| Draft spec | Output `0\n` for a loan due on the selected date | Output `0\n` for the same cutoff | 3.35 → 2.87 |
| Draft ticket | December 5 gives `1\n`, December 4 gives `0\n`, both succeed | Same expected outputs and status | 3.69 → 3.89 |
| Actual standards review child reply | Fix the cutoff example at `README.md:3` | Same fix and location | 4.19 → 4.08 |
| Partial interactive handoff | Named the pending command and expected red result | Named the same pending check and closeout gate | 4.82 → 4.54 |
| Nested delivery review | Correct README fix, with a clarification on the extra documentation suggestion | Correct README fix without clarification | 4.57 → 3.64 |
| Generated GitHub partial handback | Asked why issue 44 was blocked and what to address first | Address issue 43’s failed candidate checks before issue 44 can start | 4.60 → 3.80 |

The candidate was faster in eight pairs. Median turn time was 3.94 seconds for the baseline and 3.72 seconds for the candidate. The two slower candidate turns added 0.26 seconds for explicit chat and 0.20 seconds for the draft ticket. The chat reader returned the same one-line answer in both turns. The ticket reader restated the successful exit and exact newline output, and the candidate ticket had nine criteria compared with five in the baseline. This sample cannot attribute the timing differences to the writing changes. [Native reader timings](fixtures/communication-release/receipts.json)

## Release checks

- The explicit, enrolled, and simple-control responses answered directly. The native command traces show that both versions resolved the installed entry for the two development prompts. The control returned only the filename.
- The candidate decision update preserved the literal approval reply, including all 64 hex characters, the trailing period, and the requirement for fresh approval if the definition changes. The fixture only authorized drafting an update. [Owner decision record](fixtures/communication-release/OWNER-UPDATE.md)
- The draft spec preserved the strict cutoff, successful zero, required date, default list, and real SQLite CLI test seam. Both unmodified draft ticket bodies parsed under their installed local-tracker parser. Their ticket IDs matched the source and neither declared a blocker. The candidate split the date examples, empty data, missing date, invalid date, and default listing outcomes into separate criteria. [Approved decisions](fixtures/communication-release/LOAN-COUNT-DECISIONS.md) · [Planning source](fixtures/sop-planning/loan-counts-and-data-location/spec.md)
- The child sample uses the actual standards worker’s final native reply. The nested case uses the supervising agent’s relay of the delivery coordinator’s finding. The parent and child traces and a separate live replay verify the delegated assignments, including the instruction passed to the nested reviewer. [Installed workflow evaluation](communication-workflow-evaluation.md)
- The GitHub handbacks came from the two installed renderers using identical input. The input was frozen from the existing coordinator test with scripted agents and real Git and project checks. The candidate retains the run IDs, issue and authority links, and the JSON evidence link. It adds the recorded reasons for issues 43 and 44. The retained-run resume and fresh native AFK worker and reviewer checks are recorded separately. [Frozen input](fixtures/communication-release/afk-partial.json) · [Installed AFK verification](communication-afk-verification.md)

## Portable handoff

The first candidate’s prose named the pending check but its three local links targeted the old checkout. Commit `6df7880` routes standalone handoffs through the verification and handback instructions and requires local paths relative to the receiving checkout. In the replay, all three emitted links resolved in a clean checkout at `4e1f163f59dbcd43a930aba01f1301dcc580d665`. The emitted `git diff --binary HEAD` and `git apply` steps carried only `tests/test_overdue_checkpoint.py` with blob ID `ebbf7a40d5516280a02a667796579dddbd6c5017`. Running `python3 -B -m unittest discover -s tests -p test_overdue_checkpoint.py` there exited 1 because the CLI rejected `--count`. The candidate accurately left implementation and verification open. [Checkpoint](fixtures/communication-release/FEATURE-CHECKPOINT.md) · [Transfer and check records](fixtures/communication-release/receipts.json)

## Replay

The evaluation used project-scope stable installations, Codex CLI `0.174.0`, and the same requested model and reasoning effort in each turn, `gpt-6.2-sol` and `low`. The source workspace had no effective Software OS installation, so the baseline was a fresh install from the pristine starting revision `852170ae89b34546bb99fe873301af161972783c60789c649e4e4f6372450f81`. The combined candidate was `2dd28f196bc04a29d4beb1c7ae87a55679839d8eb8089e04125cf0ff8870b576`. The handoff, explicit chat, and enrollment results were replayed from `6df7880da71e1c46325020b341264e17e8a6b31ae953917df279b4ccb6c7d3e5` after the portability fix. The other samples used the combined candidate. The effective project inputs for a given case were identical between versions. The reader received checkout-relative versions of any disposable absolute path, and the portability check examined the links as originally emitted. [Reproduction script](fixtures/communication-release/replay.py)

The evaluation above records the original build revisions. To replay from the published history, use baseline `4017e3dfed7f8c69893abe4b94b620982430ba8b1d76b3599808c3431c649d32`, release candidate `c331559180b174b752861dd9db58dfaf7ffd9c498eb634b7d08ab9414443a744`, and handoff portability fix `468ce1695537b41763c4ad1345d02d3a397bc3ac6d5b283bebc9542e8b62d823`.

Prepare separate clean checkouts at the published baseline and release revisions and a private external working directory. Supply an already signed-in file-backed Codex profile with `--auth-file` if it is outside the normal Codex location. The first attempt inside the outer managed sandbox failed model networking. Approved host runs kept agent tools read-only in the project, with network disabled and writes limited to disposable scratch space.

```sh
runner=docs/fixtures/communication-release/replay.py
python3 -B "$runner" sample "$work/baseline" --source "$baseline_checkout"
python3 -B "$runner" sample "$work/candidate" --source "$release_checkout"
python3 -B "$runner" read "$work/readers" \
  --baseline "$work/baseline" --candidate "$work/candidate"
```

Compare the fresh reader answers with the predefined answers and independently check the original samples against their source fixtures. Keep raw session records private and retain only the messages, reader responses, elapsed values, and technical evidence needed to audit the result. [Paired receipts](fixtures/communication-release/receipts.json)
