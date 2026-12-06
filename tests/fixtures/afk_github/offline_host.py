"""Replay the model and sandbox transport while the installed AFK CLI owns the run."""

import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def sandbox(arguments, worktree):
    command = arguments[arguments.index("--") + 1:]
    if command[:2] == ["/bin/sh", "-c"] and command[3:4] == ["sandbox-probe"]:
        Path(command[4]).write_bytes(b"scoped")
        return 0
    if command[:2] == ["/bin/sh", "-c"] and command[3:4] == ["review-sandbox-probe"]:
        assert Path(command[4]).is_file()
        return 0
    return subprocess.run(command, cwd=worktree).returncode


def event(kind, **fields):
    print(json.dumps({"type": kind, **fields}))


def implement(worktree, assignment):
    ticket = assignment["ticket"]
    number = ticket["id"].split("-", 1)[0]
    worker_id = {"01": "43", "02": "44", "03": "45"}.get(number, number)
    files = {
        "43": ("equipment.py", "tests/test_equipment.py"),
        "44": ("equipment.py", "tests/test_equipment.py"),
        "45": ("README.md", "docs/database-location.md"),
    }
    fixture = Path(os.environ["AFK_TEST_EQUIPMENT_EDITS"]) / worker_id
    if "github" in ticket["id"]:
        assert f"https://github.com/acme/equipment/issues/{number}" in ticket["markdown"]
    for name in files[worker_id]:
        destination = worktree / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(fixture / name, destination)
    event("thread.started", thread_id=f"fixture-worker-{ticket['id']}")


def review(arguments, assignment):
    patch = Path(assignment["patch"])
    payload = assignment["patch_content"]
    assert payload["encoding"] in ("utf-8", "base64")
    contents = (payload["content"].encode("utf-8") if payload["encoding"] == "utf-8"
                else base64.b64decode(payload["content"], validate=True))
    assert assignment["offset"] == 0 and assignment["length"] == len(contents)
    assert assignment["patch_size"] == len(contents) and contents == patch.read_bytes()
    assert assignment["patch_sha256"] == assignment["slice_sha256"] == hashlib.sha256(contents).hexdigest()
    assert all(f"diff --git a/{name}".encode() in contents for name in (
        "equipment.py", "tests/test_equipment.py", "README.md", "docs/database-location.md",
    ))
    event("thread.started", thread_id="fixture-reviewer")
    binding = {key: assignment[key] for key in ("revision", "patch_size", "patch_sha256", "offset", "length", "slice_sha256")}
    schema = Path(arguments[arguments.index("--output-schema") + 1])
    assert set(json.loads(schema.read_text(encoding="utf-8"))["required"]) == binding.keys() | {
        "verdict", "blockers", "summary",
    }
    answer = Path(arguments[arguments.index("--output-last-message") + 1])
    answer.write_text(json.dumps({
        **binding, "verdict": "passed", "blockers": [],
        "summary": "Scripted reviewer inspected the equipment delivery fixture patch.",
    }), encoding="utf-8")


def codex(arguments):
    assert not any(name in os.environ for name in (
        "GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN", "GH_DEBUG",
    ))
    assert "permissions.software-os-afk.network.enabled=false" in arguments
    worktree = Path(arguments[arguments.index("-C") + 1])
    if arguments[0] == "sandbox":
        return sandbox(arguments, worktree)
    assert arguments[0] == "exec"
    assignment = json.loads(sys.stdin.read().split("\n\n", 1)[1])
    if "ticket" in assignment:
        implement(worktree, assignment)
        schema = Path(arguments[arguments.index("--output-schema") + 1])
        assert set(json.loads(schema.read_text(encoding="utf-8"))["required"]) == {"outcome", "reason"}
        answer = Path(arguments[arguments.index("--output-last-message") + 1])
        answer.write_text(json.dumps({"outcome": "completed", "reason": "Applied the ticket fixture."}),
                          encoding="utf-8")
    else:
        review(arguments, assignment)
    event("turn.completed")
    return 0


if __name__ == "__main__":
    sys.exit(codex(sys.argv[1:]))
