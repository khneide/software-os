# Codex installation lifecycle implementation plan

**Ready to start.** The [installation design](installation-design.md) settles the product decisions for this release. Use a local checkout as the installation source. Support stable global and project installations, plus editable installations for projects. The first milestone validates how Codex selects the effective installation. The on-disk layout depends on that result.

## 1. Prove project precedence in a fresh Codex session

Use a disposable user profile and two Git worktrees. Give global A and project B different markers in both the Software OS entry and one pinned upstream skill. Invoke plain `$software-os` from the project root, a nested directory, the second repository, and outside Git. Record the Codex version, paths actually read, and markers returned. Exercise an upstream call from the selected entry. The existing project discovery pilot explicitly disabled the personal skill, and Codex documents that same-name entries can both appear. [Previous discovery pilot](fixtures/sop-release/regressions.md) · [Codex local skill discovery](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

**Decision.** If both entries can be selected, prototype a small common entry that resolves the current worktree's managed installation first and the global installation second. Verify that selecting either exposed entry reaches the same effective bundle, including when only the project or only the global installation exists. Choose the simplest layout that passes. Record the result before committing the installer to that layout. If neither approach works with ordinary invocation, report the observed host limitation before changing the user experience.

**Result.** Codex CLI 0.174.0 exposed both same-name entries, and plain invocation did not reliably select the project copy. Both managed launchers resolved the same project bundle. A single installed scope and global invocation outside Git also worked. Use the shared launcher and keep its bundles outside Codex skill discovery. [Live precedence pilot](fixtures/sop-release/installation-precedence.md)

## 2. Implement scoped install and status

Extend [the existing installer](../scripts/install_codex.py). Proposed command surface: `install --global`, `install --project`, `install --project --editable`, `status`, `upgrade` and `uninstall`. Use explicit scope for mutations. Unqualified status reports the effective installation from the current directory and any global fallback. Keep the existing script path and accept the current no-argument install and `--link` invocation as compatibility aliases for project installs.

Reuse the upstream lock, license checks, and content digests. Record the installation's scope, mode, Software OS revision and content identity, upstream lock, and owned files. Distinguish checkout edits at the same Git revision. Store stable bundle paths relative to their installation. Stage and validate the complete copy before activating it. Keep the global operation independent of the current working directory and locate a project by its Git worktree root.

**Acceptance.** Install globally outside Git and locally from a nested directory. Repeating the same install succeeds. Moving the original checkout leaves both stable installs functional. Status identifies the active version, scope, and fallback. An unrelated same-name skill survives installation.

## 3. Route interactive and unattended work through the effective installation

Use the selection verified in step 1 for status, interactive upstream calls, repository enrollment, and capture of new unattended runs. Carry the selected bundle through nested skill calls and across launch and target directories during bootstrap. Preserve integrity checks and the retained execution snapshot used to resume an approved run. Update evaluation helpers that directly read the old project-relative resolution file. [Interactive lookup](../skills/software-os/references/discovery.md#run-an-installed-upstream-stage) · [Unattended capture](../skills/software-os/scripts/afk_bundle.py) · [Enrollment template](../skills/software-os/assets/enrollment.md) · [Release evaluator](../scripts/evaluate_sop.py) · [Handoff replay](../scripts/replay_sop_handoffs.py)

**Acceptance.** Interactive lookup and unattended preparation select the same pinned bundle for global-only, project-only, and overlapping installations. A global-only session can start discovery before a project exists. A previously approved run resumes using its retained files after an upgrade.

## 4. Implement project-only editable installs and legacy migration

Connect the project to its development checkout through installer-managed paths. Show the source checkout in status. Pick up edits to instructions, scripts, and references in a fresh session. Reconcile added or removed pinned skills when editable install is repeated. An editable upgrade identifies the checkout whose Git revision controls the version. Reject global editable mode before writing files.

Recognize the old project resolution record, copied installations, reused skills, and personal development symlinks. Show the affected scope and offer migration through the installer. A personal development link can become a stable global install. A maintainer can choose an editable install in a named project and see the effect of retiring the old personal link. Preserve external skill files, locally modified material, and the source checkout. A legacy path recorded as reused does not establish ownership. [Legacy record and reuse behavior](../scripts/install_codex.py) · [Installer fixtures](../tests/test_install_codex.py)

**Acceptance.** Exercise accepted and declined migration with a personal symlink and with a legacy project that reused a personal dependency. Verify the resulting scope and file ownership. Edit a test skill and observe the edit only in the editable project. Detaching the install preserves its source.

## 5. Implement upgrade, uninstall, and enrollment cleanup

For stable upgrades, stage and verify the replacement, serialize changes to the same scope, and switch the active installation as a unit. Report the previous and new versions. Recover cleanly from interruption and allow retry. Uninstall only installer-owned material. Report the resulting effective installation, including successful repeat removal. If removing a project install leaves enrollment pointing to an unavailable skill, offer to remove its managed section using the existing enrollment helper. Preserve project-authored instructions. [Enrollment helper](../skills/software-os/scripts/enrollment.py)

**Acceptance.** Inject a failed upgrade before activation, verify the old version still runs, and retry successfully. Exercise both uninstall orders, edited enrollment text, an independently installed skill, and overlapping lifecycle operations on one scope.

## 6. Verify the release from ordinary copies

Run the repository suite with `python3 -B -m unittest discover -s tests`. Extend the installed release evaluation with a disposable Codex profile. Install global A and project B, upgrade global to C, then remove B. Verify the first repository observes A → B → B → C and the second observes A → A → C → C. Repeat with global C removed first. At each transition, compare status with the entry and upstream skill actually used in a fresh session. Also upgrade a project stable copy independently and check the other repository. Run the editable loop separately. Record versions, commands, and observed results. [Acceptance scenario](installation-design.md#acceptance-scenario) · [Installed release evaluation](sop-release-evaluation.md)

## 7. Finish with user-facing installation and usage documentation

Update the [README installation and usage guide](../README.md#install-for-codex-in-one-repository) using the verified commands. Lead with the two choices, global and project, and give a copyable example of each from a local Software OS checkout. Show how to open a fresh session, invoke `$software-os` for a first task, and optionally enable the repository default. Follow with status, upgrade, uninstall, project precedence and fallback, and the migration prompt an existing user will see. Give maintainers a short project-only editable example, the edit/test loop, and when to rerun the installer.

**Done when** a user following the README in a clean environment can install at either scope, use the skill, check which version ran, upgrade, and remove it without manipulating files. Replay the published examples and check links and command help before marking the work complete.
