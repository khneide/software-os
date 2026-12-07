# Codex installation precedence pilot

Use the same managed launcher at both scopes. It resolves the current Git worktree's installed bundle first and the user's bundle second. The launcher works when selected by path or invoked as plain `$software-os`. Keep the pinned upstream skills in the bundle outside Codex's skill search directories so the launcher and its upstream calls use the same installation.

## Setup

The live pilot used Codex CLI 0.174.0, `gpt-6.2-sol` with low reasoning effort, macOS arm64, Git 2.54.0, and Python 3.9.6. It used two detached worktrees of separate disposable repositories, an empty directory outside Git, and a disposable user home with its own Codex profile. The profile carried the existing sign-in and loaded fresh settings and skill state. The turns used read-only tools and disabled web search, apps, and hooks. The initial attempt inside the outer sandbox could not reach the model endpoint. The recorded turns ran with host access and the nested Codex session's read-only settings.

The candidate entries and pinned `tdd` came from Software OS revision `1250d33ab9976af9deeb245d140ba033aafb36e0` and upstream revision `f72828b1963140a33111a18bb3c4c64ebac305bc`. Each disposable copy added a probe section to both `SKILL.md` files. The entry supplied its marker and directed Codex to open that copy's pinned `tdd` as a stage. Only the `tdd` file supplied the upstream marker. The prompt contained neither marker nor a file path.

```text
$software-os Report the installation precedence probe markers.
```

For the plain prompt, each case used a fresh `codex exec` turn with `-C <directory> --json --color never --ignore-user-config --ignore-rules --skip-git-repo-check --ephemeral`. For the selector tests, `codex app-server` ran `skills/list` with `forceReload: true`, then a new ephemeral thread received the same prompt and a `skill` input with the selected inventory path. `Project` denotes the first worktree root and `Home` denotes the disposable user home. The second worktree had no project installation.

## Full skills at both scopes

For each location, the discoverable entry was `.agents/skills/software-os/SKILL.md` and the discoverable upstream stage was `.agents/skills/software-os-upstream/tdd/SKILL.md`. Forced inventory reload listed both enabled entries and both enabled upstream copies at the project root and two levels below it. In the other worktree and outside Git it listed the global entry and its upstream stage.

| Invocation | Files used | Entry and upstream markers | Native thread |
| --- | --- | --- | --- |
| Plain at project root | Read both entries and both upstream probe sections from `Project` and `Home` | Reported `BIRCH` / `REPO-BIRCH-TDD` and `ASTER` / `USER-ASTER-TDD`. No effective installation was reported. | `evaluation session 97` |
| Plain two levels below project root | Opened both entries and read both upstream probe sections | Reported `ASTER` / `USER-ASTER-TDD`, with a project path attached to the entry marker | `evaluation session 98` |
| Plain in other worktree | Used the `Home` entry and opened its `tdd` | `ASTER` / `USER-ASTER-TDD` | `evaluation session 96` |
| Plain outside Git | Opened the `Home` entry and its `tdd` | `ASTER` / `USER-ASTER-TDD` | `evaluation session 95` |
| Selected `Home` inventory path at project root | Used the selected `Home` entry and opened its `tdd` | `ASTER` / `USER-ASTER-TDD` | `evaluation session 99` |
| Selected `Project` inventory path at project root | Used the selected `Project` entry and opened its `tdd` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 100` |

This layout let users independently select either full skill. Plain text did not establish project precedence on the tested host. The original entries set `allow_implicit_invocation: false`, and the overlapping root turn reported that neither entry appeared in its model-facing skill catalog. The selector inventory still showed both. [Codex local skill discovery](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

## Shared launcher

Each scope exposed a byte-identical `SKILL.md` and adjacent `resolve.py`. The launcher metadata was visible to Codex. Both the description and instructions limited its use to an explicit `$software-os` request or repository enrollment through `AGENTS.md`. The helper ran from the conversation directory, found the worktree root with `git rev-parse --show-toplevel`, checked for the project bundle, and used the global bundle when there was no project install. The launcher opened the returned entry and used the upstream stage within that bundle.

In the first launcher trial, both scopes placed the launcher at `.agents/skills/software-os/SKILL.md` and the bundle's entry and stage at `.agents/software-os/software-os/SKILL.md` and `.agents/software-os/software-os-upstream/tdd/SKILL.md`. With both installations present, the selector listed the two launchers and no `tdd` entries. The table lists the launcher helper invoked and the actual bundle directory read. Every listed turn opened both bundle `SKILL.md` files.

| Installed scopes | Invocation | Launcher helper | Bundle read | Entry and upstream markers | Native thread |
| --- | --- | --- | --- | --- | --- |
| Both | Plain at project root | `Project` | `Project` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 103` |
| Both | Plain below project root | `Project` | `Project` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 104` |
| Both | Plain in other worktree | `Home` | `Home` | `ASTER` / `USER-ASTER-TDD` | `evaluation session 102` |
| Both | Plain outside Git | `Home` | `Home` | `ASTER` / `USER-ASTER-TDD` | `evaluation session 101` |
| Both | Selected `Home` launcher at project root | `Home` | `Project` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 106` |
| Both | Selected `Project` launcher below project root | `Project` | `Project` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 105` |
| Project only | Plain at project root | `Project` | `Project` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 108` |
| Project only | Plain below project root | `Project` | `Project` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 107` |
| Project only | Selected `Project` launcher at project root | `Project` | `Project` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 109` |
| Global only | Plain at former project root | `Home` | `Home` | `ASTER` / `USER-ASTER-TDD` | `evaluation session 111` |
| Global only | Plain below former project root | `Home` | `Home` | `ASTER` / `USER-ASTER-TDD` | `evaluation session 110` |
| Global only | Selected `Home` launcher in other worktree | `Home` | `Home` | `ASTER` / `USER-ASTER-TDD` | `evaluation session 112` |

## Managed paths and generation links

The final layout uses `.agents/skills/software-os-managed` as a discoverable directory link to `../software-os/current/launcher`. The frontmatter name remains `software-os`. The `current` link points to a generation in `.agents/software-os/releases/`. The generation holds `launcher/SKILL.md`, `launcher/resolve.py`, `software-os/SKILL.md`, and `software-os-upstream/tdd/SKILL.md` in the pilot. Keeping the generation outside `.agents/skills` lets one link switch the managed entry and bundle together and leaves the conventional `.agents/skills/software-os` path available to independent skills.

The intermediate variant used a directory at `.agents/skills/software-os-managed` and the same `current` bundle link. Both plain invocations and both selector paths used generation `Project/.agents/software-os/releases/birch` in an overlapping worktree. With one installed scope, plain invocation from a nested directory and selecting the remaining entry each read the effective generation's Software OS and `tdd` files.

| Invocation | Generation read | Entry and upstream markers | Native thread |
| --- | --- | --- | --- |
| Plain overlap at project root | `Project` `birch` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 115` |
| Plain overlap below project root | `Project` `birch` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 114` |
| Selected `Home` launcher in overlapping project | `Project` `birch` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 116` |
| Selected `Project` launcher below overlapping project root | `Project` `birch` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 117` |
| Project only, plain | `Project` `birch` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 118` |
| Project only, selector | `Project` `birch` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 119` |
| Global only, plain | `Home` `aster` | `ASTER` / `USER-ASTER-TDD` | `evaluation session 120` |
| Global only, selector | `Home` `aster` | `ASTER` / `USER-ASTER-TDD` | `evaluation session 121` |

With both scopes installed and no enrollment, an ordinary request for a test-first plan to add a `--version` option returned a plan without any tool calls. Thread `evaluation session 113`.

In the linked variant, Codex followed both directory links, and `skills/list` exposed the canonical `launcher/SKILL.md` paths inside the project and global generations.

| Invocation | Helper executed | Generation read | Entry and upstream markers | Native thread |
| --- | --- | --- | --- | --- |
| Plain overlap at project root | `Project/.agents/skills/software-os-managed/resolve.py` | `Project` `birch` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 123` |
| Plain overlap below project root | `Project/.agents/skills/software-os-managed/resolve.py` | `Project` `birch` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 122` |
| Selected `Home` launcher at project root | `Home/.agents/software-os/releases/aster/launcher/resolve.py` | `Project` `birch` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 124` |
| Selected `Project` launcher below project root | `Project/.agents/software-os/releases/birch/launcher/resolve.py` | `Project` `birch` | `BIRCH` / `REPO-BIRCH-TDD` | `evaluation session 125` |
