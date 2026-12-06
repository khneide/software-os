# Software OS

Software OS is a portable skill for software development. It guides new-project discovery and bootstrap, onboarding, small changes, features, bug fixes, and refactors. It also reviews proposed tests against public behavior and existing tests. In Codex, one delivery request can continue through planning, supervised implementation and verification. Prepare bounded unattended execution from a local Markdown backlog, one GitHub issue, or a GitHub spec with selected child tickets. [Skill entry](skills/software-os/SKILL.md) · [Agent Skills specification](https://agentskills.io/specification)

Codex CLI `0.174.0` on macOS is the tested host. The release matrix exercises local Markdown for both delivery modes. Supervised delivery follows the project's configured tracker and authorized operations. Bounded AFK uses one local Git checkout, sequential ticket execution and explicit approval of the exact run definition. Live hosted-tracker and additional-host parity remain unverified. [Installed release evaluation](docs/sop-release-evaluation.md) · [AFK instructions](skills/software-os/references/afk.md)

## Install for Codex in one repository

You need Codex, Git, Python 3.9 or later, and a local checkout of Software OS. Run the installer from the directory where you will launch Codex in the target Git worktree. Replace the quoted path with the absolute path to your Software OS checkout.

```sh
python3 '/absolute/path/to/software-os/scripts/install_codex.py'
```

The installer copies Software OS to `.agents/skills/software-os/` and the selected Matt Pocock skills and MIT license to `.agents/skills/software-os-upstream/`. It works offline from the bundled [upstream lock](vendor/mattpocock-skills.lock.json). A matching local skill already visible to Codex is reused. When multiple local copies are visible or a copy differs, the installer reports the paths for you to resolve. The install exposes pinned skills under local names such as `tdd`. Codex lists skills from the independently installed upstream plugin under `mattpocock-skills:*`.

To develop against the checkout, run the same command with `--link`. This links the project’s missing skills to the Software OS checkout and reuses a matching personal development symlink such as `~/.agents/skills/software-os`. Start a fresh Codex session after changing the linked checkout.

To update a copied installation, move the installer-created copies to a backup location outside Codex’s skill search paths. Rerun the installer from the updated checkout and start a fresh Codex session. Refresh enrollment separately if the managed instructions need an update.

Maintainers can compare an upstream candidate with the current pin, test it in a disposable checkout, and restore the previous package if necessary. [Upstream upgrade and rollback workflow](docs/sop-upstream-upgrade.md)

## Use Software OS

Open a fresh Codex session in the target repository and start a request with `$software-os`.

| Task | Example request |
| --- | --- |
| Explore a new idea | `$software-os Help me define the first useful version of a tool for tracking borrowed equipment.` |
| Start an agreed new project | `$software-os Bootstrap the equipment tracker from our agreed brief in ../equipment-tracker. Build the first slice and write the initial backlog.` |
| Onboard a repository | `$software-os Onboard this repository and establish a baseline from the project's own checks.` |
| Deliver a feature | `$software-os Deliver a way to count equipment loans, count those overdue on a date I choose, and find where the data is stored.` |
| Deliver an approved backlog | `$software-os Deliver the approved backlog in .scratch/loan-count/spec.md.` |
| Fix a bug | `$software-os Fix the formatter error on an empty input. Reproduce it with a focused test and run the relevant project checks.` |
| Review a proposed test | `$software-os Review the test in my diff. Which public behavior does it check, and would it still pass after a refactor that preserves that behavior?` |
| Prepare unattended implementation from Markdown | `$software-os Prepare an unattended run for the approved project scope. Show me the exact run definition and digest before launch.` |
| Prepare unattended implementation from one GitHub issue | `$software-os Prepare a local AFK run for https://github.com/acme/equipment/issues/57. Show me the definition and digest.` |
| Prepare unattended implementation from a GitHub spec | `$software-os Prepare a local AFK run for https://github.com/acme/equipment/issues/42 with tickets #43, #44 and #45. Show me the definition and digest.` |

For an idea without a repository, open a session from a checkout where the skill is already installed. Name the new project's intended directory separately when it is known. Once the new checkout exists, you can install the skill there and use a backlog reference to continue in a fresh session. [New-project discovery](skills/software-os/references/discovery.md#new-project-discovery) · [Bootstrap](skills/software-os/references/bootstrap.md)

### Run unattended from GitHub

Start with an open, ready-labeled issue, or ask Software OS to plan and publish a spec and tickets using `to-spec` and `to-tickets`. Software OS uses the local GitHub CLI to capture the selected issues, acceptance criteria, and native or text-backed dependencies. If GitHub needs setup, choose a browser CLI login or a fine-grained token entered privately. Software OS verifies the login and the repository access before continuing. You can remember separate connections for work and personal repositories or choose a connection for one request. [GitHub connections](skills/software-os/references/github.md) · [GitHub import](skills/software-os/references/afk.md#import-github-issues) · [GitHub publication](skills/software-os/references/discovery.md#publish-planning-artifacts-to-github)

Review the target checkout, issue sources, checks, base and full definition. To start, reply `I approve <exact SHA-256>. Launch this run.` If interrupted, ask `$software-os Resume the same run with my approved digest <SHA-256>.` Keep the approved snapshots for local recovery. The handback links ticket outcomes to the original issues and reports the local integration commit and verification. [AFK approval and recovery](skills/software-os/references/afk.md#obtain-and-verify-approval)

## Make it the repository default in Codex

| In Codex, ask | Effect |
| --- | --- |
| `$software-os Make Software OS the default here.` | Adds a versioned section to the root `AGENTS.md`, creating the file if needed. Start a fresh session to use the default. |
| `$software-os Refresh this repository's Software OS instructions.` | Syncs the managed section with the installed skill's bundled revision. Repeating a refresh at the same revision leaves the file intact. |
| `$software-os Stop using Software OS by default here.` | Removes the managed section and preserves project-authored text. An otherwise empty file created by enrollment is removed. |

If someone has edited the managed section, the helper stops for owner review. After removing enrollment, start a fresh session to return to one-off invocation. To uninstall as well, remove the copies or links created by the installer in this project. Reused skills belong to their original installations.

## Project status

The installed procedure release covers a feature from one request, supervised delivery from an existing backlog, and bounded AFK delivery from the same unchanged local spec and tickets. The release matrix includes installation, enrollment, bootstrap with exact-revision CI, and legacy AFK recovery. [Installed release evaluation](docs/sop-release-evaluation.md) · [Release roadmap](SOFTWARE-OS.md#15-agreed-release-roadmap)

Run `python3 -m unittest discover -s tests` from the Software OS checkout for the regression suite. Maintainers can replay individual handoffs, the whole procedure, and dependency rollback. [Replay commands](docs/sop-replay-evaluation.md) · [Rollback commands](docs/sop-upstream-upgrade.md)
