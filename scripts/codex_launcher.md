---
name: software-os
description: Open the effective Software OS installation for an explicit $software-os request or when required by repository enrollment.
---

Use this launcher only when the user explicitly invokes `$software-os` or repository enrollment in `AGENTS.md` directs you to use Software OS.

1. From the conversation's working directory, run `python3 -B "<this launcher directory>/resolve.py"`. Locate the directory containing this `SKILL.md` using the skill inventory.
2. Open the absolute `entry` returned by the resolver and follow its instructions. Keep that entry and the returned `upstream_paths` for this request, including when working in another directory.
