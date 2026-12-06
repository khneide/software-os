# Software OS

Software OS is a portable skill for software development. It guides new-project discovery and bootstrap, onboarding, small changes, features, bug fixes, and refactors. It also reviews proposed tests against public behavior and existing tests. Codex can prepare, run, and recover explicitly approved unattended implementation in one local Git checkout. [Skill entry](skills/software-os/SKILL.md) · [Agent Skills specification](https://agentskills.io/specification)

Codex CLI `0.174.0` is the first tested integration. The humanize and p-limit pilots exercised test review, repository enrollment, and interactive workflows. Other agents have their own installation paths, invocation syntax and rules for loading project instructions. Support on those agents remains unverified. [Pilot results](docs/v1-release-evaluation.md)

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
| Prepare unattended implementation | `$software-os Prepare an unattended run for the approved project scope. Show me the exact run definition and digest before launch.` |

For an idea without a repository, open a session from a checkout where the skill is already installed. Name the new project's intended directory separately when it is known. Once the new checkout exists, you can install the skill there and use a backlog reference to continue in a fresh session. [New-project discovery](skills/software-os/references/discovery.md#new-project-discovery) · [Bootstrap](skills/software-os/references/bootstrap.md)

## Make it the repository default in Codex

| In Codex, ask | Effect |
| --- | --- |
| `$software-os Make Software OS the default here.` | Adds a versioned section to the root `AGENTS.md`, creating the file if needed. Start a fresh session to use the default. |
| `$software-os Refresh this repository's Software OS instructions.` | Syncs the managed section with the installed skill's bundled revision. Repeating a refresh at the same revision leaves the file intact. |
| `$software-os Stop using Software OS by default here.` | Removes the managed section and preserves project-authored text. An otherwise empty file created by enrollment is removed. |

If someone has edited the managed section, the helper stops for owner review. After removing enrollment, start a fresh session to return to one-off invocation. To uninstall as well, remove the copies or links created by the installer in this project. Reused skills belong to their original installations.

## Project status

V2 passed its release evaluation in Codex. An equipment-loan pilot went from an idea to a working Git checkout, with a Buildbot run that caught a deliberate regression and a passing run after the fix. A fresh Codex session then picked up the project's first backlog item using the v1 feature workflow. [V2 evaluation](docs/v2-release-evaluation.md#release-result) · [V1 evaluation](docs/v1-release-evaluation.md) · [Release roadmap](SOFTWARE-OS.md#15-agreed-release-roadmap)

V3 passed its installed release evaluation with Codex CLI `0.174.0` on macOS. The pilot verified approved dependency scheduling, recovery after an interrupted integration, partial handback, and rejection of missing or stale approval. Use the AFK reference to prepare, launch, resume, and inspect a run. [V3 release evaluation](docs/v3-release-evaluation.md) · [AFK instructions](skills/software-os/references/afk.md)

Run `python3 -m unittest discover -s tests` from the Software OS checkout to check enrollment and AFK behavior. [Skill instructions](skills/software-os/SKILL.md)
