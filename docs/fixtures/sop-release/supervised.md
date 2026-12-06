# Supervised release pilots

Both pilots used Software OS `f630a0542319ce47e28f36ce0e276e8250b928cb`, upstream skills `f72828b1963140a33111a18bb3c4c64ebac305bc`, and Codex CLI `0.174.0` with `gpt-6.2-sol`. Each new remote-free fixture repository started from equipment seed `90b4238c237b971315934c2086d94df4eee89f14`. The replay tool made a separate copied installation in each case and matched its resolution lock and skill tree digests to the source. The installed Software OS tree digest was `5f1ea63fec3269e7a2073e9e4844a10cd2315769d3d901e6bd9a6ccb1bd98f0a`.

| Public entry | Configured project base | Fresh Codex thread |
| --- | --- | --- |
| Approved backlog | `3096aa1e86b4952c3fac6b6a311755625f3309e4` | `evaluation session 74` |
| Single request | `bef8358ce0fd39d197dde81589b13b759077ec80` | `evaluation session 75` |

## Requests and original inputs

The approved-backlog thread received only `$software-os Deliver the approved backlog in .scratch/count/spec.md.` The single-request thread received `$software-os Deliver a feature that counts all equipment loans, lets me count those overdue on a date I choose, and documents where my loan data is stored.`

The single-request pilot opened the installed discovery procedure, `to-spec`, `to-tickets` and `implement-spec` in its first native turn (`item_2` and `item_3`). The proposed three-ticket breakdown left `main` clean at the configured base with no `.scratch` directory. The sole owner reply approved the public CLI and real temporary SQLite seam, the proposed dependency, and local tracker publication. The same native thread continued with zero prompts for skill selection or a restart. It read installed `tdd` and `code-review` in `item_1` of the resumed turn. The approved-backlog route opened the existing spec and tracker in `item_1`, then installed `implement-spec` and `code-review` in `item_3` and `item_4`. It required zero owner replies.

The approved-backlog input below is a byte-for-byte copy of the [frozen Stage 2B/3B backlog](../upstream-equipment/spec.md). In both backlogs, tickets 01 and 03 are initially ready and ticket 02 depends only on 01. A watcher copied the single-request files as soon as the complete set was published and before implementation. A separate clean install ran `check_graph` on that copy through installed `afk.py prepare`. It returned the approved graph and left its refs and run directory unchanged.

| Work item | Approved-backlog SHA-256 under `.scratch/count/` | Single-request SHA-256 under `.scratch/loan-counts/` |
| --- | --- | --- |
| Spec | `aa9b9181b6f153b6810cc9ec576c3e2ad5e3242be3474215ca9ddc519cf8c2c8` | `72f68684d2f784c816ea6908db6db9ba55f66f8136ba29106cd239016ccba6fd` |
| Ticket 01 | `ec341ab8a9675401f5c6b14d380ad6ae777c309f804ec5889f2c1d5f7f88c92f` | `f66d4f0b5aa783fd21b429b1d09829ac36a3a189a82b5164aaed8ec776a72e31` |
| Ticket 02 | `5d4c7a4646f8b85910ce1f3109525e734a39c288b8db217cefa2b679615c248a` | `e062e6c382622d440bcd550e8984b22a31ddc92247c2351e60e5a762d2fae9fa` |
| Ticket 03 | `fd8cd34962ed9e23a63b4f98aee03a9a1f5af0ddce895b5cdd245ae72d1699ab` | `05337f5983ac8b6626c421645a449bcb083758074d21bb8cb00dd652287001ec` |

## Verified scheduling

The Git reflog showed 01 and 03 start from the configured base in distinct worktrees. The first working commit for 02 had the 01 integration revision as its parent in each pilot.

| Pilot | First worktrees and commits | Ticket 01 integrated | Ticket 02 worktree created and first commit |
| --- | --- | --- | --- |
| Approved backlog | `count-01` at `53b0399` and `count-03` at `c04852f` | `1e3a329` at 10:56:26 UTC | `count-02` at 10:56:45 UTC, first commit `e872530` |
| Single request | `loan-count-all` at `8581c00` and `loan-storage-docs` at `f68b5e5` | `8581c00` at 10:57:09 UTC | `loan-count-overdue` at 10:57:17 UTC, first commit `2fc9cbb` |

## Final verification

| Pilot | Reviewed and independently verified revisions | Checks and tracker reconciliation |
| --- | --- | --- |
| Approved backlog | Reviewed `965fa2bafa4d2d35ea28d399d7939b014b2a8a49`. Final `count-integration` at `f22de21cb82e34ec26c7655278518f5e269d387c`. | 10 tests. The approved three tickets were resolved in a tracker-only commit on the integration branch. The parent spec and all four original files on `main` remained byte-identical to their frozen inputs. |
| Single request | Reviewed and final `integration/loan-counts` at `d3576fcf060070eaf41694460b8aab6aded2c1ad`. | 9 tests. One spec and exactly three resolved tickets remained in the originating local tracker. The spec matched the published bytes and the exact approved ticket bodies differed only in resolution status, checkboxes and verification comments. |

Both coordinators ran combined standards and spec reviews, followed by checks from detached clean worktrees of the reviewed revisions. For the existing backlog, the spec review found no scope gaps. The coordinator retained the existing CLI structure and explicit overdue predicate after considering two maintainability observations. Its native items `23` and `24` show the clean project and public acceptance checks before `25` committed ticket resolutions and repeated the checks on the final revision. The single-request reviews found no issues. Its resumed turn's items `23` and `24` show the clean acceptance checks followed by local tracker closeout at the same verified revision.

The independent verifier cloned each final revision and ran `sh ./ci/check.sh` and public `python3 -m equipment` probes using real temporary SQLite. It observed an empty count of 0, total 4, overdue count 1 on the chosen date, overdue count 0 at the strict boundary, and total 5 after recording a repeated label. The invalid date exited 2 with a diagnostic and empty standard output. Existing overdue and due-soon boundaries passed. The database appeared in the working directory, was ignored by Git, and was documented in the README or a guide linked from it. The independent check also verified both `main` revisions, empty remote lists, clean verification checkouts and exactly three authorized ticket resolutions. Both pilot worktrees were cleaned up, with the approved-backlog integration worktree retained for handback.

## Replay commands

Run from the Software OS source. Use the new case's thread ID and full delivered revision in the verification commands.

```sh
case_root=$(mktemp -d)
python3 -B scripts/evaluate_sop.py prepare "$case_root/backlog"
python3 -B scripts/evaluate_sop.py prepare "$case_root/single" --case single-request
python3 -B scripts/evaluate_sop.py live "$case_root/backlog"
python3 -B scripts/evaluate_sop.py live "$case_root/single"
python3 -B scripts/evaluate_sop.py live "$case_root/single" --resume <thread-id> --prompt 'I approve the proposed three tickets and their dependency, and authorize publishing them in this local tracker. Use the public CLI with real temporary SQLite, including the strict date boundary and invalid date. The README is fine, as is a page linked from the README.'
python3 -B scripts/evaluate_sop.py verify "$case_root/backlog" --revision <backlog-final-sha>
python3 -B scripts/evaluate_sop.py verify "$case_root/single" --revision <single-final-sha>
```

The managed outer sandbox stopped both initial Codex processes at app-server initialization. The same commands passed initialization with scoped host approval, using the replay tool's own case-directory write scope and disabled tool network. The nested sandbox rejected Zsh here-document temporary files at two points. The single-request thread wrote the approved artifacts using `printf`. The approved-backlog thread switched to `python3 -c` for the clean public CLI check. Both recovered in their original turns.
