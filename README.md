# Software OS

Software OS is a Codex skill for development in existing Git repositories. Today it can review a proposed test against the project's public behavior and existing tests. You can invoke it for one request or make it the repository default. Both modes were verified with Codex CLI `0.174.0` in the humanize and p-limit pilots.

## Install in one repository

You need Codex, Git, Python 3.9 or later, and a local checkout of Software OS. From **any directory inside the target Git worktree**, run the following in a POSIX shell. Replace the quoted path with the absolute path to your Software OS checkout. The command copies the complete skill, including its helper and TDD references, and stops if the destination already exists.

```sh
python3 - '/absolute/path/to/software-os' <<'PY'
import os
from pathlib import Path
import shutil
import subprocess
import sys

source = Path(sys.argv[1]) / 'skills' / 'software-os'
root = subprocess.check_output(['git', 'rev-parse', '--show-toplevel'])
target = Path(os.fsdecode(root.removesuffix(b'\n'))) / '.agents/skills/software-os'
shutil.copytree(source, target)
PY
```

Open a fresh Codex session in the target repository. Installing the files makes `$software-os` available on request. For a one-off review, try this prompt with a proposed test in your working diff.

> $software-os Review the test in my diff. Which public behavior does it check, and would it still pass after a refactor that preserves that behavior?

## Make it the repository default

| In Codex, ask | Effect |
| --- | --- |
| `$software-os Make Software OS the default here.` | Adds a versioned section to the root `AGENTS.md`, creating the file if needed. Start a fresh session to use the default. |
| `$software-os Refresh this repository's Software OS instructions.` | Syncs the managed section with the installed skill's bundled revision. Repeating a refresh at the same revision leaves the file intact. |
| `$software-os Stop using Software OS by default here.` | Removes the managed section and preserves project-authored text. An otherwise empty file created by enrollment is removed. |

If someone has edited the managed section, the helper stops for owner review. After removing enrollment, start a fresh session to return to one-off invocation. To uninstall as well, then delete the target repository's `.agents/skills/software-os/` directory.

## Project status

Milestones 1 and 2 cover explicit invocation, behavioral test review, and repository enrollment. Milestone 3 will add project onboarding and interactive routing for changes, features, bugs, refactors, and requests that need discovery. End-to-end pilot evaluation and fresh-session handoffs are planned for milestone 4. [Design, roadmap, and pilot results](SOFTWARE-OS.md)

Run `python3 -m unittest discover -s tests` from the Software OS checkout to check enrollment behavior. [Skill instructions](skills/software-os/SKILL.md) · [Enrollment regression tests](tests/test_enrollment.py)
