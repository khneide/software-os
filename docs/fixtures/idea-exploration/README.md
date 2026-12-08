# Installed idea exploration replay

The fixture follows Mara Lin, a fictional software engineer whose saved website still describes founder and advisory work. Her profile, site and research notes are synthetic. The four research notes identify who collected the evidence, its intended use, and its limits. Each ordinary website run starts with the same prompt and has the same project files, including all four notes. The owner’s answers determine which notes bear on the decision.

Use a clean checkout of the Software OS revision under test, Python 3.9 or later, Git, and a signed-in Codex CLI. Create a private working directory outside this checkout. The baseline used CLI `0.174.0`, `gpt-6.2-sol` and `low` reasoning. Choose the same model and reasoning effort for paired baseline and candidate runs.

```sh
replay_dir=$(mktemp -d)
git clone --local . "$replay_dir/source"
git -C "$replay_dir/source" switch --detach 360ae7b858b0bac2f1bbb9f841b3585775ee5fba04655b1f1d3fd26214c29175
runner=docs/fixtures/idea-exploration/replay.py

python3 -B "$runner" "$replay_dir/interview" prepare --source "$replay_dir/source"
python3 -B "$runner" "$replay_dir/referral" prepare --source "$replay_dir/source"
python3 -B "$runner" "$replay_dir/interview" turn
python3 -B "$runner" "$replay_dir/referral" turn
```

For each branch, review the actual question and answer it in character. Resume that trial with `turn --reply '<your in-character answer>'`. Use `turn --new-session --reply '<ordinary request pointing to the saved brief>'` to test a fresh handoff in the same project. `prepare --case` also accepts `contrary`, `exploration-only`, `greenfield`, `link-repair`, and `approved`. In the contrary case only the replacement search log is staged where the original was. The approved case receives its approved brief, link repair begins with a wrong link, and greenfield begins with an empty directory and a separate global install.

The runner prepares a fresh stable installation and checks its version and bundle digests. Each trial gets its own project, Codex profile, and scratch directory. The runner copies a file-backed sign-in into that profile for the duration of a turn. Use `turn --auth-file <path>` if the signed-in profile is elsewhere. The model connection requires access to the Codex service. Agent tools have local project and scratch access with networking disabled. The evaluator checkout and sibling trials are excluded from the agent’s filesystem access.

Keep the [owner answer sets](evaluator/owner.md) and [scoring criteria](evaluator/scoring.md) outside the launched workspace. The local `inputs.json` records settings and the initial project hashes. The private `turns/` directory contains the actual owner prompts, native JSONL traces, stderr and results. Compare the results against the traces and the final project files. Keep the raw profile and tool logs private. [Baseline evaluation](baseline.md)
