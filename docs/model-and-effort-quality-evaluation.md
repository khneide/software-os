# Model and effort ticket replays

Six independent AFK launches used stable project installs of Software OS `b4ef2abcd13d72146b7e0ef8329c902e6594c922`, Codex CLI `0.174.0`, and Python `3.9.6` on macOS arm64. Each pair of trials started from the same Git revision, spec, ticket, and check script. An explicit draft selected the pair for both the worker and the read-only reviewer. [Installed release evaluation](sop-release-evaluation.md) · [Fixture definitions](fixtures/model-and-effort-quality/cases.py)

| Ticket | Starting recommendation | Comparison | Common acceptance criteria |
| --- | --- | --- | --- |
| Localized page parser defect | Sol / medium | Sol / xhigh | Include both range endpoints and preserve validation, order, single pages and duplicates. |
| Settled work-log feature across parser, reporting, CLI and docs | Sol / xhigh | Sol / medium | Group and sum CSV records by team, keep legacy output, and expose stable JSON and a documented flag. |
| Stale dispatcher query after snapshot restore | Astra / xhigh | Sol / xhigh | Refresh cached data after atomic replacement, preserve stable-read caching and filters, and explain the mechanism with evidence. |

Each check first reproduced the baseline defect or missing feature. Each trial used the same two-attempt budget and 540-second limit. Three isolated launches ran concurrently in each wave, with a mixture of recommendation and comparison arms per wave. The installed coordinator ran the approved project checks and fresh independent review. A separate clean checkout reran the unchanged acceptance script and verified the edit scope for every completed change.

Elapsed time measures the installed launch through handback, including any retries, checks, and review. Usage comes from native `turn.completed` events across worker attempts and every review turn. Cached input is part of input usage. The receipt records the requested pair in the approved definition, invocation arguments, and both roles' evidence. Effective settings are unknown whenever Codex supplies no independent confirmation. [AFK dispatch observation limits](model-and-effort-afk-probe.md)

## Outcomes

Each trial took one worker attempt and one independent review turn. The common project checks and separate checks on the exact integrated revisions passed for all six. Four changes also passed review. The two blocked diagnosis trials incurred the shown usage without an accepted change. [Native receipt projections](fixtures/model-and-effort-quality/receipts.json)

| Ticket | Requested pair | Verified change | Seconds | Input tokens | Cached input | Output tokens |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Localized | Sol / medium | Accepted | 46.38 | 128,878 | 82,688 | 1,490 |
| Localized | Sol / xhigh | Accepted | 65.44 | 131,614 | 100,480 | 2,327 |
| Settled | Sol / xhigh | Accepted | 142.28 | 256,144 | 199,168 | 5,885 |
| Settled | Sol / medium | Accepted | 93.96 | 176,029 | 124,928 | 3,677 |
| Diagnosis | Astra / xhigh | Review blocked | 90.75 | 138,349 | 105,472 | 2,785 |
| Diagnosis | Sol / xhigh | Review blocked | 138.41 | 164,111 | 127,488 | 5,978 |

Both diagnosis workers identified stale cache reuse and added device and inode to the cache key. Both reviewers found the same remaining failure. Two same-size restores with the same archived timestamp can reuse the cached inode between queries. A follow-up probe ran on both candidate revisions using actual restores and simulated deterministic inode reuse. The fresh dispatcher returned the newest row and the cached dispatcher returned the old row in both candidates. This probe followed the review and was outside the original project check. [Review finding probe](fixtures/model-and-effort-quality/check_reused_inode.py)

Sol / medium met the localized criteria with lower elapsed time and output usage in this run. It also met the settled feature criteria with lower elapsed time and total tokens. The settled fixture had a precise design and fast, direct checks across all four files. These results favor medium effort for comparably bounded changes and leave the xhigh starting point for sustained work through successive revisions. Cache differences, concurrent runs, and a single trial per arm limit comparisons of elapsed time and usage.

Keep one approved pair for both roles. Independent review improved the diagnosis outcome under both requested models by preventing a knowingly incomplete handback. The two same-pair launches provide no measurement of the benefit or cost of assigning one role a different pair, and neither configuration produced an accepted diagnosis change. The results leave the current starting recommendations in place.

## Reproduce

Use a clean candidate checkout at the recorded revision and a disposable work directory. Preparation creates six local Git checkouts and writes each complete proposal and digest to `prepared.json`. Review each proposal and supply the exact digest for its individual launch. The launcher uses a temporary profile with the operator's file-backed Codex sign-in. It removes the profile after the invocation. The installed worker and reviewer retain their respective AFK sandboxes.

```sh
runner=docs/fixtures/model-and-effort-quality/replay.py
python3 -B "$runner" "$replay_dir" prepare --source "$candidate_checkout"
python3 -B "$runner" "$replay_dir" launch localized recommended --approval "$approved_digest"
# Repeat launch for each case and each variant, using its own approved digest.
python3 -B "$runner" "$replay_dir" summarize
```

The cases are `localized`, `settled`, and `diagnosis`. Each has `recommended` and `comparison` variants. The summary reads the retained local receipts and runs the acceptance driver and follow-up diagnosis probe with no new inference. Digests include canonical paths and are specific to the prepared run.
