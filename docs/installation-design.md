# Software OS installation lifecycle

**Agreed product design, December 6, 2026.** A Codex user chooses where Software OS should be available. A global install serves their user account. A project install serves one Git worktree and takes precedence there. Both use a local Software OS checkout as the source for this release. For commands available in the current implementation, see the [installation guide](../README.md#install-for-codex-in-one-repository).

The [implementation plan](installation-implementation-plan.md) sequences host validation, lifecycle changes, release verification, and user documentation.

## What users can do

| Operation | Global | Project |
| --- | --- | --- |
| Install | Run from any directory. In a fresh Codex session, use Software OS in any project or to explore an idea before creating a repository. | Run from anywhere inside the target worktree. A fresh session there uses the project's Software OS version and its pinned dependencies. |
| Status | Identify the installed global version, if present. | Show the effective version, which scope supplies it, and any global version the project overrides. For an editable install, show the source checkout. |
| Upgrade | Apply the version from the selected checkout to the global installation. Projects using the global version pick it up in fresh sessions. | Upgrade the selected project's stable installation and its dependencies together. Other projects keep their versions. |
| Uninstall | Remove the managed global installation. Projects with their own installations continue to work. | Remove the managed project installation. Report the effective global version afterward, or that Software OS is now unavailable here. |

Ordinary installs create stable copies that work after the source checkout is edited, moved, or removed. The selected installation supplies the Software OS entry and every pinned dependency used by interactive and unattended workflows. An upgrade reports the old and new versions. If it fails, the previous installation remains usable and the operation can be retried. Reinstalling the same version and uninstalling an absent installation both succeed with a clear status.

The installer handles file placement and tracks ownership so upgrades and removals preserve independently installed skills. When it encounters a legacy installation or a hand-created symlink, it identifies the affected scope and offers to migrate it. Migration preserves the source checkout and unrelated skills. Users can complete the entire lifecycle without managing symlinks or moving directories by hand.

Installation makes `$software-os` available for explicit invocation. Making it the project default is a separate opt-in through repository enrollment. If project uninstall would leave enrollment pointing to an unavailable skill, offer to remove the managed section of `AGENTS.md` and preserve project-authored instructions. [Enrollment behavior](../README.md#make-it-the-repository-default-in-codex)

## Maintainer workflow

**Editable installation is project-only.** A maintainer can keep a stable global version for everyday work and install the development checkout into a test project with the proposed `--editable` option.

1. Edit Software OS in the source checkout, run the relevant tests, and start a fresh Codex session in the test project. Changes to existing instructions, scripts, and references take effect without reinstalling.
2. Select the editable version through Git in the source checkout. An upgrade request for that project explains which checkout it follows. Rerun the editable installer to reconcile a change to the bundled dependency set or to exercise a change to the installer itself.
3. Uninstall the editable project installation to detach the project. The checkout is preserved and the normal global fallback applies.
4. Before release, exercise stable install, upgrade from the previous revision, and uninstall in a disposable Codex environment. Check both scopes with ordinary copies to catch files or dependencies available only in the development checkout.

## Acceptance scenario

Use two repositories and three distinguishable revisions. Check the effective entry and a pinned dependency in a fresh Codex session at each step.

| Action | Repository with project installation | Other repository |
| --- | --- | --- |
| Install A globally | A | A |
| Install B in the first repository | B | A |
| Upgrade global to C | B | C |
| Uninstall B from the first repository | C | C |

Also exercise the reverse removal order. Uninstalling global C while project B exists leaves B usable in the first repository and removes availability in the other.

## Implementation gaps

The current installer supports project copies and development links. It verifies the upstream lock and license, reuses a single matching skill across scopes, and rejects duplicate discoverable copies. The new design needs a global destination, ownership records for the full installation, managed migration and lifecycle operations, and verified project precedence in Codex. The interactive instructions and unattended runtime also need to resolve dependencies from the effective installation. Fresh-session selection with distinct global and project versions is the first behavior to validate. [Current installer](../scripts/install_codex.py) · [Installer tests](../tests/test_install_codex.py) · [Interactive dependency lookup](../skills/software-os/references/discovery.md#run-an-installed-upstream-stage) · [Unattended dependency lookup](../skills/software-os/scripts/afk_bundle.py)

## Deferred improvements

- **Distribution without a checkout.** A downloadable release could supply the same installer and pinned bundle. A registry or package manager is a later distribution choice. The global and project lifecycle should work the same regardless of how the user obtains the release.
- **Additional AI agents.** Extend the same two scopes to another agent after verifying its discovery paths, project precedence, and fresh-session behavior. Codex is the first supported target.
