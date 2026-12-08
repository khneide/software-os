# Software OS

Software OS is a Codex skill for exploring ideas, onboarding to repositories, and shipping verified software changes. Use it to plan and deliver features, diagnose bugs, guide refactors, or review a proposed test. It supports supervised delivery and approved unattended implementation from a local Markdown backlog or selected GitHub issues. [Skill entry](skills/software-os/SKILL.md) · [Agent Skills specification](https://agentskills.io/specification)

<a name="install-for-codex-in-one-repository"></a>

## Quick start for Codex

You need Codex CLI, Git 2.30 or later to clone this SHA-256 repository, and Python 3.9 or later. The tested host is Codex CLI `0.174.0` on macOS. [Release evaluation](docs/sop-release-evaluation.md)

1. In a directory where you keep your tools, clone the Software OS source and save its absolute path for the next command.

   ```sh
   git clone https://github.com/khneide/software-os.git
   software_os_source="$(cd software-os && pwd)"
   ```

2. In the same terminal, change into the Git worktree you want Codex to work on. Replace `/path/to/your/project` with that project's path. Install into the project and check that the status reports the project scope.

   ```sh
   cd /path/to/your/project
   python3 "$software_os_source/scripts/install_codex.py" install --project
   python3 "$software_os_source/scripts/install_codex.py" status
   ```

3. Still in your project worktree, launch a fresh session with `codex` and enter this prompt.

   ```text
   $software-os Onboard this repository and establish a baseline from the project's own checks.
   ```

   For this first run, choose a project with a check documented in its README. Expect Codex to find and run the project check and report the command and result.

## Installation scopes

A **project install** applies to one Git worktree and takes precedence over a global install in that worktree. A **global install** applies to your user account and works in any project or outside Git. To install globally, run this from any directory.

```sh
python3 "$software_os_source/scripts/install_codex.py" install --global
```

Both install commands work offline after cloning. They make stable copies of Software OS and the pinned Matt Pocock skills, with their respective MIT notices. The copies keep working if the source checkout moves. For the commands below, replace `/absolute/path/to/software-os` with the source checkout's path. [Upstream lock](vendor/mattpocock-skills.lock.json) · [Installation lifecycle evaluation](docs/sop-release-evaluation.md#scoped-installation-lifecycle)

## Use Software OS

Software OS can suggest a model and reasoning effort based on the task and the settings available for the current turn. For unattended runs, the model and effort appear in the definition you approve. You can also save an AFK default in the project's `.software-os/config.json`. [Interactive guidance](skills/software-os/references/interactive.md#model-and-reasoning-effort) · [AFK project default](skills/software-os/references/afk.md#draft-the-run)

## Make it the repository default in Codex

You can opt in from a Codex session in the worktree. Start a fresh session after changing enrollment.

| In Codex, ask | Effect |
| --- | --- |
| `$software-os Make Software OS the default here.` | Adds a versioned section to the worktree root's `AGENTS.md`, creating the file if needed. |
| `$software-os Refresh this repository's Software OS instructions.` | Syncs the managed section with the effective installation's bundled revision. |
| `$software-os Stop using Software OS by default here.` | Removes the managed section. An otherwise empty file created by enrollment is removed. |

The helper preserves project-authored text and stops for owner review if someone edited the managed section. After removing enrollment, you can still invoke `$software-os` explicitly wherever it is installed.

## Check, upgrade, or uninstall

Run status from the directory where you launch Codex. It shows the effective managed scope, mode, revision, bundle digest, upstream revision, and global fallback when a project installation is active. Add `--global` or `--project` to inspect a single scope.

```sh
python3 '/absolute/path/to/software-os/scripts/install_codex.py' status
```

To upgrade, point to the Software OS checkout with the version you want. Run `--global` from any directory or `--project` from the target worktree. When the version changes, the installer reports the previous and new revisions. Start a fresh Codex session to use the updated version.

```sh
python3 '/absolute/path/to/software-os/scripts/install_codex.py' upgrade --global
```

```sh
python3 '/absolute/path/to/software-os/scripts/install_codex.py' upgrade --project
```

To uninstall, run the command for the scope you want to remove. Use the same working directory rules as for upgrade.

```sh
python3 '/absolute/path/to/software-os/scripts/install_codex.py' uninstall --global
```

```sh
python3 '/absolute/path/to/software-os/scripts/install_codex.py' uninstall --project
```

Uninstall reports the resulting effective installation and preserves independently installed skills. Removing the project installation reveals the global version, if present, in a fresh session. If project uninstall leaves an enrolled worktree without a managed installation, enter `y` when prompted to remove the managed section from `AGENTS.md` or press Enter to keep it.

## Migrate an earlier installation

If `status` reports a legacy installation, run the suggested `install` command to preview migration. Use `install --project` in the worktree to migrate a legacy project copy or `install --global` to migrate a recognized personal development link to a stable global copy. When asked `Migrate these legacy paths? [y/N]`, enter `y` to accept the listed changes or press Enter to keep the earlier installation. The installer archives the listed paths and preserves the source checkout, reused skills, and modified files. Retained skills can still appear in the Codex skill list.

## Develop in an editable project

From a test worktree, run the project installer against your Software OS development checkout. If that worktree already has a stable installation, run `uninstall --project` before switching modes.

```sh
python3 '/absolute/path/to/software-os/scripts/install_codex.py' install --project --editable
```

Edit the source checkout, run its tests, then try the changes in a fresh Codex session in the test worktree. Existing skill instructions, scripts, and references update directly from the checkout. Rerun the editable install when the pinned dependency bundle changes or when testing installer changes. `status` and `upgrade --project` show the checkout the editable installation follows. `uninstall --project` detaches it while preserving that checkout. If migration retires a personal development link, Codex loses that link's user-wide entry. [Upstream upgrade and rollback workflow](docs/sop-upstream-upgrade.md)

## More ways to use Software OS

| Task | Example request |
| --- | --- |
| Explore a new idea | `$software-os Help me define the first useful version of a tool for tracking borrowed equipment.` |
| Explore an open-ended change | `$software-os I'd like to revamp my personal site to help me land a great engineering job. My saved site and career profile are in this folder.` |
| Resume from an agreed brief | `$software-os Pick up from our agreed brief in brief.md.` |
| Start an agreed new project | `$software-os Bootstrap the equipment tracker from our agreed brief in ../equipment-tracker. Build the first slice and write the initial backlog.` |
| Deliver a feature | `$software-os Deliver a way to count equipment loans, count those overdue on a date I choose, and find where the data is stored.` |
| Deliver an approved backlog | `$software-os Deliver the approved backlog in .scratch/loan-count/spec.md.` |
| Fix a bug | `$software-os Fix the formatter error on an empty input. Reproduce it with a focused test and run the relevant project checks.` |
| Review a proposed test | `$software-os Review the test in my diff. Which public behavior does it check, and would it still pass after a refactor that preserves that behavior?` |
| Prepare unattended implementation from Markdown | `$software-os Prepare an unattended run for the approved project scope. Show me the exact run definition and digest before launch.` |
| Prepare unattended implementation from one GitHub issue | `$software-os Prepare a local AFK run for https://github.com/acme/equipment/issues/57. Show me the definition and digest.` |
| Prepare unattended implementation from a GitHub spec | `$software-os Prepare a local AFK run for https://github.com/acme/equipment/issues/42 with tickets #43, #44 and #45. Show me the definition and digest.` |

For an idea without a repository, use a global installation from any directory or launch from a worktree with a project installation. Name the new project's intended directory when it is known. Once the new checkout exists, you can use a backlog reference to continue in a fresh session there. [New-project discovery](skills/software-os/references/discovery.md#new-project-discovery) · [Bootstrap](skills/software-os/references/bootstrap.md)

For open-ended changes, describe what you hope to achieve and point to the context you have. Software OS uses that context to identify the next decision and investigate what would change it. You can ask to explore only or carry the agreed brief into planning, authorized delivery and review after release. [Idea exploration](skills/software-os/references/idea-exploration.md)

### Run unattended from GitHub

Start with an open, ready-labeled issue, or ask Software OS to plan and publish a spec and tickets using `to-spec` and `to-tickets`. Software OS uses the local GitHub CLI to capture the selected issues, acceptance criteria, and native or text-backed dependencies. If GitHub needs setup, choose a browser CLI login or a fine-grained token entered privately. Software OS verifies the login and the repository access before continuing. You can remember separate connections for work and personal repositories or choose a connection for one request. [GitHub connections](skills/software-os/references/github.md) · [GitHub import](skills/software-os/references/afk.md#import-github-issues) · [GitHub publication](skills/software-os/references/discovery.md#publish-planning-artifacts-to-github)

Review the target checkout, issue sources, checks, base and full definition. To start, reply `I approve <exact SHA-256>. Launch this run.` If interrupted, ask `$software-os Resume the same run with my approved digest <SHA-256>.` Keep the approved snapshots for local recovery. The handback links ticket outcomes to the original issues and reports the local integration commit and verification. [AFK approval and recovery](skills/software-os/references/afk.md#obtain-and-verify-approval)

## Project status

Supervised delivery follows the project's configured tracker and authorized operations. Unattended delivery uses one local Git checkout, sequential ticket execution, and explicit approval of the exact run definition. The release evaluation covers both delivery modes with local Markdown. Separate GitHub evaluations cover live import, bounded execution from saved snapshots, and connection and permission checks. Additional host parity remains unverified. [GitHub evaluation](docs/github-afk-slice-5-evaluation.md) · [AFK instructions](skills/software-os/references/afk.md)


The installed idea exploration evaluation covers a new idea, an open-ended change with different owner goals, a saved brief resumed in a fresh session, and an authorized local site preview. The replay used fictional hiring evidence and local verification. Live Ghost editing, AWS changes, and hiring outcomes remain unverified. [Idea exploration release evaluation](docs/idea-exploration-release-evaluation.md)

The installed procedure release covers a feature from one request, supervised delivery from an existing backlog, and bounded AFK delivery from the same unchanged local spec and tickets. The release matrix includes installation, enrollment, bootstrap with exact-revision CI, and legacy AFK recovery. [Installed release evaluation](docs/sop-release-evaluation.md) · [Release roadmap](SOFTWARE-OS.md#15-agreed-release-roadmap)

Run `python3 -B -m unittest discover -s tests` from the Software OS checkout for the regression suite. Maintainers can replay individual handoffs, the whole procedure, and dependency rollback. [Replay commands](docs/sop-replay-evaluation.md) · [Rollback commands](docs/sop-upstream-upgrade.md) · [Publication checks](docs/publication-plan.md#check-a-proposed-release)

## License

Software OS uses the [MIT License](LICENSE). The bundled Matt Pocock skills carry their [own MIT notice](vendor/mattpocock-skills/LICENSE).
