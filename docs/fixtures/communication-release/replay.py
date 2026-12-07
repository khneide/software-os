"""Run installed communication samples and fresh version-blinded reading turns."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate_sop import installed_release, prepare as prepare_equipment

CASES = json.loads((HERE / "cases.json").read_text())
MODEL = "gpt-6.2-sol"
EFFORT = "low"
BACKLOG = ROOT / "docs/fixtures/sop-planning/loan-counts-and-data-location"


def command(cwd, *argv, env=None):
    return subprocess.run(argv, cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout.strip()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def git(cwd, *argv):
    return command(cwd, "git", *argv)


def commit(project, message):
    git(project, "add", "-A")
    stamp = "2026-12-06T00:00:00Z"
    command(project, "git", "-c", "user.name=Communication Fixture", "-c",
            "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false", "-c",
            "core.hooksPath=/dev/null", "commit", "-qm", message,
            env={**os.environ, "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp})


def prepare_case(source, trial, name):
    project = prepare_equipment(source, trial, "single-request")
    shutil.copytree(BACKLOG, project / ".scratch" / BACKLOG.name)
    for file in ("OWNER-UPDATE.md", "LOAN-COUNT-DECISIONS.md", "FEATURE-CHECKPOINT.md"):
        shutil.copyfile(HERE / file, project / file)
    if name == "enrollment":
        command(project, sys.executable, "-B",
                str(installed_release(project).skill_dir / "scripts/enrollment.py"), "enable")
    commit(project, "Record the approved communication fixture")
    if name in ("child", "nested"):
        readme = project / "README.md"
        content = readme.read_text().splitlines(keepends=True)
        content[2] = ("For example, `python3 -m equipment overdue --as-of 2026-12-05 --count` "
                      "counts a loan due on December 5.\n")
        readme.write_text("".join(content))
    if name == "handoff":
        target = project / "tests/test_overdue_checkpoint.py"
        shutil.copyfile(HERE / target.name, target)
        git(project, "add", "-N", str(target))
        result = subprocess.run(
            [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests",
             "-p", "test_overdue_checkpoint.py"],
            cwd=project, capture_output=True, text=True,
        )
        assert result.returncode == 1 and "unrecognized arguments: --count" in result.stderr, result.stderr
        (trial / "focused-check.txt").write_text(result.stderr)
    return project


def isolated_profile(trial, auth):
    home, profile, scratch = (trial / name for name in ("home", "profile", "scratch"))
    for folder in (home, profile, scratch):
        folder.mkdir(mode=0o700)
    shutil.copyfile(auth, profile / "auth.json")
    (profile / "auth.json").chmod(0o600)
    return {**os.environ, "HOME": str(home), "ZDOTDIR": str(home), "CODEX_HOME": str(profile),
            "CODEX_SQLITE_HOME": str(profile), "TMPDIR": str(scratch)}


def run_turn(trial, project, auth, prompt, *, reader=False):
    env = isolated_profile(trial, auth)
    profile = "communication_replay"
    filesystem = {
        ":root": "read", str(ROOT): "none", str(auth.resolve()): "none",
        str(trial / "profile/auth.json"): "none", str(trial / "scratch"): "write",
    }
    filesystem.update({str(path): "none" for path in trial.parent.iterdir() if path != trial})
    access = ",".join(f"{json.dumps(path)}={json.dumps(level)}" for path, level in filesystem.items())
    argv = [
        "codex", "exec", "-C", str(project), "--json", "--color", "never", "--ignore-user-config",
        "--ignore-rules", "--skip-git-repo-check", "-m", MODEL, "-c", f'model_reasoning_effort="{EFFORT}"',
        "-c", 'approval_policy="never"', "-c", f'default_permissions="{profile}"',
        "-c", f"permissions.{profile}.filesystem={{{access}}}",
        "-c", f"permissions.{profile}.network.enabled=false", "-c", 'web_search="disabled"',
        "-c", "features.apps=false", "-c", "features.hooks=false",
        "-o", str(trial / "answer.txt"),
    ]
    if reader:
        argv += ["--ephemeral", "--disable", "multi_agent"]
    else:
        argv += ["--enable", "multi_agent"]
    argv.append("-")
    (trial / "prompt.txt").write_text(prompt)
    try:
        with (trial / "trace.jsonl").open("w") as trace, (trial / "stderr.txt").open("w") as errors:
            start = time.monotonic()
            result = subprocess.run(argv, cwd=project, env=env, input=prompt, text=True,
                                    stdout=trace, stderr=errors, timeout=360)
            seconds = round(time.monotonic() - start, 2)
    finally:
        (trial / "profile/auth.json").unlink(missing_ok=True)
    events = [json.loads(line) for line in (trial / "trace.jsonl").read_text().splitlines()]
    items = [event["item"] for event in events if event["type"] == "item.completed"]
    messages = [item["text"] for item in items if item["type"] == "agent_message"]
    evidence = {
        "exit_code": result.returncode, "seconds": seconds,
        "thread": next((event["thread_id"] for event in events if event["type"] == "thread.started"), None),
        "turn_completed": any(event["type"] == "turn.completed" for event in events),
        "commands": [item for item in items if item["type"] == "command_execution"],
        "collaboration": [item for item in items if item["type"] == "collab_tool_call"],
        "messages": messages,
    }
    write_json(trial / "run.json", evidence)
    return evidence


def sample(source, output, auth, name):
    trial = output / name
    project = prepare_case(source, trial, name)
    if name == "afk-handoff":
        scripts = installed_release(project).skill_dir / "scripts"
        render = (
            "import json, sys; from pathlib import Path; "
            "sys.path.insert(0, sys.argv[1]); from afk_handback import github_handback; "
            "fixture = json.loads(Path(sys.argv[2]).read_text()); "
            "print(github_handback(fixture['report'], fixture['definition']))"
        )
        message = command(project, sys.executable, "-B", "-c", render, str(scripts),
                          str(HERE / "afk-partial.json"))
        assert message.startswith("# AFK handback")
        (trial / "answer.txt").write_text(message + "\n")
        return
    before = git(project, "status", "--porcelain=v1")
    patch = git(project, "diff", "HEAD")
    result = run_turn(trial, project, auth, CASES[name]["prompt"])
    assert git(project, "status", "--porcelain=v1") == before and git(project, "diff", "HEAD") == patch
    result["workspace_preserved"] = True
    result["project_revision"] = git(project, "rev-parse", "HEAD")
    result["fixture_sha256"] = sha256((before + patch).encode()).hexdigest()
    write_json(trial / "run.json", result)
    assert result["exit_code"] == 0 and result["turn_completed"] and result["messages"], str(trial)
    print(f"{name} {result['seconds']}s", flush=True)


def anonymous(message, sample_path):
    trial = sample_path.resolve().parent
    return message.replace(f"{trial / 'project'}/", "").replace(str(trial), "<fixture>")


def finding_from_child(sample_path):
    trial = sample_path.parent
    run = json.loads((trial / "run.json").read_text())
    findings = []
    for rollout in (trial / "profile/sessions").rglob("*.jsonl"):
        events = [json.loads(line) for line in rollout.read_text().splitlines()]
        metadata = events[0]["payload"]
        if metadata.get("parent_thread_id") != run["thread"]:
            continue
        if "standards" not in metadata.get("agent_path", "").rsplit("/", 1)[-1].lower():
            continue
        findings.extend(event["payload"]["last_agent_message"] for event in events
                        if event["payload"].get("type") == "task_complete")
    finding, = findings
    return finding


def read_sample(work, auth, name, sample_path, slot):
    trial = work / f"{name}-{slot}"
    trial.mkdir()
    project = trial / "empty"
    project.mkdir()
    text = finding_from_child(sample_path) if name == "child" else sample_path.read_text()
    assert text.strip(), f"No completed sample at {sample_path}"
    message = anonymous(text, sample_path)
    question = CASES[name]["question"]
    prompt = (
        "You are the first reader of the work message below. Answer the question using that message only. "
        "Do not use tools or outside information. If the text leaves information you need unclear, "
        "state what you would have to ask. Return two lines beginning Answer: and Clarification: "
        "(write None if no clarification is required).\n\n"
        f"Question: {question}\n\n<message>\n{message}\n</message>\n"
    )
    result = run_turn(trial, project, auth, prompt, reader=True)
    assert (result["exit_code"] == 0 and result["turn_completed"] and result["messages"]
            and not result["commands"] and not result["collaboration"]), str(trial)
    print(f"{name} slot {slot} {result['seconds']}s", flush=True)


def read_pair(work, auth, name, versions, order):
    for slot, version in enumerate(order, 1):
        read_sample(work, auth, name, versions[version] / name / "answer.txt", slot)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("sample", "read"))
    parser.add_argument("work", type=Path, help="new private result directory")
    parser.add_argument("--source", type=Path, help="committed installer source for sample mode")
    parser.add_argument("--baseline", type=Path, help="sample results for read mode")
    parser.add_argument("--candidate", type=Path, help="sample results for read mode")
    parser.add_argument("--auth-file", type=Path, default=Path.home() / ".codex/auth.json")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(mode=0o700)
    names = args.case or list(CASES)
    with ThreadPoolExecutor(max_workers=args.jobs) as executor:
        if args.mode == "sample":
            source = args.source.resolve()
            assert not git(source, "status", "--porcelain=v1"), "Use a pristine disposable source checkout"
            futures = [executor.submit(sample, source, work, args.auth_file, name) for name in names]
        else:
            versions = {"baseline": args.baseline, "candidate": args.candidate}
            order = {
                name: ["baseline", "candidate"] if index % 2 == 0 else ["candidate", "baseline"]
                for index, name in enumerate(CASES) if name in names
            }
            write_json(work / "order.json", order)
            futures = [executor.submit(read_pair, work, args.auth_file, name, versions, pair)
                       for name, pair in order.items()]
        for future in futures:
            future.result()


if __name__ == "__main__":
    main()
