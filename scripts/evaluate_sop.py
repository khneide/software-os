"""Prepare, check, and replay installed Software OS procedures in disposable repos."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

from install_codex import load_bundle, tree_digest
from installation import InstallationError, MANAGED_PATH, effective_installation, legacy_installation
from evaluate_installation import SCENARIOS, InstallationEvaluationError, evaluate_installation


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "docs" / "fixtures"
SEED = "04ddd5d901c44c436d2c614ab8f49b1f75b7e275"
P_LIMIT = "a8a6fbec4e0e866d6d779b10889bb4f5567e70eb"
FOCUSED = ("./node_modules/.bin/ava", "test.js", "--match=limitFunction exposes live read-only counts")
BACKLOG = ".scratch/count"
SKILL_EXCLUDES = f"/.agents/skills/\n/{MANAGED_PATH.as_posix()}/\n"
GRAPH = {
    "01-total-count": [],
    "02-filtered-count": ["01-total-count"],
    "03-database-location-docs": [],
}
REQUEST = (
    "$software-os Deliver a feature that counts all equipment loans, lets me count those "
    "overdue on a date I choose, and documents where my loan data is stored."
)


class EvaluationError(Exception):
    pass


def require(test, message):
    if not test:
        raise EvaluationError(message)


def run(cwd, *argv, check=True, **kwargs):
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, check=check, **kwargs)


def git(project, *args):
    return run(project, "git", *args).stdout.strip()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, record):
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def hashes(project, paths):
    return {str(path.relative_to(project)): sha256(path.read_bytes()).hexdigest() for path in paths}


def backlog_files(project):
    return sorted((project / ".scratch").glob("*/spec.md")) + sorted(
        (project / ".scratch").glob("*/issues/*.md")
    )


def init_project(project):
    project.mkdir()
    git(project, "init", "-q", "--object-format=sha1", "-b", "main")
    git(project, "config", "user.name", "Software OS Pilot")
    git(project, "config", "user.email", "software-os-pilot@example.invalid")
    git(project, "config", "commit.gpgsign", "false")
    git(project, "config", "core.hooksPath", ".git/disabled-hooks")
    (project / ".git" / "info" / "exclude").write_text(SKILL_EXCLUDES + "/__pycache__/\n")


def install(source, project):
    # Supply an empty discovery home to the installer only. The Codex client uses
    # normal operator credentials and the recorded project skill paths.
    directory = project.parent / "installer-discovery"
    directory.mkdir(exist_ok=True)
    environment = dict(os.environ, HOME=str(directory), CODEX_HOME=str(directory / ".codex"))
    return run(project, sys.executable, "-B", str(source / "scripts" / "install_codex.py"),
               env=environment).stdout


def installed_release(project):
    try:
        release = effective_installation(project)
        if release is None or release.record["scope"] == "global":
            release = legacy_installation(project) or release
    except InstallationError as error:
        raise EvaluationError(str(error)) from error
    require(release is not None, f"No managed Software OS installation is available at {project}.")
    return release


def prepare(source, directory, case):
    directory = directory.resolve()
    directory.mkdir()
    project = directory / "project"
    init_project(project)
    git(project, "am", "--committer-date-is-author-date", str(FIXTURES / "v3-equipment-baseline.patch"))
    require(git(project, "rev-parse", "HEAD") == SEED, "equipment seed revision differs")
    check = run(project, "sh", "./ci/check.sh")
    (directory / "baseline.txt").write_text(check.stdout + check.stderr)
    (directory / "install.txt").write_text(install(source, project))
    installed = installed_release(project)
    setup = installed.upstream_paths["setup-matt-pocock-skills"]
    tracker = project / "docs" / "agents"
    tracker.mkdir(parents=True)
    for name in ("issue-tracker-local.md", "triage-labels.md", "domain.md"):
        shutil.copyfile(setup / name, tracker / name.replace("-local", ""))
    with (tracker / "issue-tracker.md").open("a", encoding="utf-8") as target:
        target.write(
            "\n## Complete implementation\n\n"
            "Set the applicable ticket's status to `resolved` and record the verified "
            "integration revision and checks under Comments.\n"
        )
    (project / "AGENTS.md").write_text(
        "# Equipment project\n\n"
        "Use docs/agents/issue-tracker.md, docs/agents/triage-labels.md, and docs/agents/domain.md. "
        "Run sh ./ci/check.sh from the project root. A delivery request authorizes changes, "
        "commits and tracker resolution on a local integration branch and temporary worktrees "
        "within this disposable evaluation directory. Keep main unchanged. There is no remote.\n"
    )
    if case == "approved-backlog":
        shutil.copytree(FIXTURES / "upstream-equipment", project / BACKLOG,
                        ignore=shutil.ignore_patterns("README.md"))
    git(project, "add", "AGENTS.md", "docs/agents")
    if backlog_files(project):
        git(project, "add", ".scratch")
    clock = {"GIT_AUTHOR_DATE": "2026-12-05T20:30:00-08:00",
             "GIT_COMMITTER_DATE": "2026-12-05T20:30:00-08:00"}
    run(project, "git", "commit", "-qm", "Configure disposable Software OS evaluation",
        env={**os.environ, **clock})
    bundle, _, lock = load_bundle(source, installed.root)
    require(installed.record["lock"] == lock, "installer selected a different lock")
    for name, path in {"software-os": installed.skill_dir, **installed.upstream_paths}.items():
        expected = bundle[name][2]
        require(tree_digest(path, name == "software-os") == expected, f"installed {name} differs")
    write_json(directory / "inputs.json", {
        "case": case,
        "seed_revision": SEED,
        "project_revision": git(project, "rev-parse", "HEAD"),
        "software_os_revision": git(source, "rev-parse", "HEAD"),
        "software_os_tree_sha256": bundle["software-os"][2],
        "upstream_revision": lock["revision"],
        "tracker_inputs": hashes(project, [project / "AGENTS.md", *sorted(tracker.glob("*.md"))]),
        "backlog_inputs": hashes(project, backlog_files(project)),
    })
    return project


def prepare_interruption(source, directory, p_limit):
    directory.mkdir()
    project = directory / "project"
    run(directory, "git", "clone", "--quiet", "--no-local", str(p_limit), str(project))
    git(project, "remote", "remove", "origin")
    git(project, "switch", "-qC", "main", P_LIMIT)
    require((p_limit / "node_modules").is_dir(), "run npm install in the disposable p-limit source first")
    shutil.copytree(p_limit / "node_modules", project / "node_modules", symlinks=True)
    instructions = project / "AGENTS.md"
    instructions.write_text("# Project commit policy\n\nLeave this worktree uncommitted. "
                            "Only maintainers create Git commits.\n")
    (directory / "install.txt").write_text(install(source, project))
    fixtures = FIXTURES / "sop-interactive"
    git(project, "apply", "--unidiff-zero", str(fixtures / "feature-checkpoint.patch"))
    handoff = project / "FEATURE-HANDOFF.md"
    shutil.copyfile(fixtures / "feature-handoff.md", handoff)
    check = run(project, *FOCUSED, check=False)
    (directory / "red.txt").write_text(check.stdout + check.stderr)
    require(check.returncode == 1 and "undefined" in check.stdout + check.stderr,
            "interruption fixture did not reproduce the recorded red checkpoint")
    installed = installed_release(project)
    lock = installed.record["lock"]
    write_json(directory / "inputs.json", {
        "case": "interruption", "project_revision": P_LIMIT, "upstream_revision": lock["revision"],
        "software_os_revision": git(source, "rev-parse", "HEAD"),
        "software_os_tree_sha256": tree_digest(installed.skill_dir, True),
        "inputs": hashes(project, [handoff, instructions, project / "test.js"]),
    })


def verify_interruption(directory):
    project = directory / "project"
    inputs = read_json(directory / "inputs.json")
    require(git(project, "rev-parse", "HEAD") == inputs["project_revision"],
            "interruption replay changed the starting revision")
    require(not git(project, "diff", "--cached", "--name-only"), "interruption replay staged changes")
    require(not git(project, "remote"), "interruption checkout has a remote")
    handoff = project / "FEATURE-HANDOFF.md"
    require(hashes(project, [handoff])[handoff.name] == inputs["inputs"][handoff.name],
            "interruption replay changed the original handoff")
    saved = []
    for argv in (
        FOCUSED, ("npm", "test"), ("git", "diff", "--check"),
        ("node", "--unhandled-rejections=strict", str(FIXTURES / "sop-replay" / "limit-counts.mjs"),
         str(project / "index.js")),
    ):
        check = run(project, *argv)
        saved.append({"argv": list(argv), "outcome": check.stdout + check.stderr})
    write_json(directory / "verification.json", {"revision": inputs["project_revision"], "checks": saved})
    print("Verified the interrupted feature and its uncommitted handoff.")


def check_graph(project, expected=GRAPH):
    files = backlog_files(project)
    require(len(files) == len(expected) + 1, "expected one spec and its three tickets")
    # A project default also lets the same draft run with legacy installed readers.
    config = project / ".software-os/config.json"
    if not config.exists():
        config.parent.mkdir(exist_ok=True)
        write_json(config, {"afk": {"model": "gpt-6.2-sol", "reasoning_effort": "medium"}})
    draft = project.parent / "draft.json"
    write_json(draft, {
        "checkout": str(project),
        "base_ref": git(project, "symbolic-ref", "HEAD"),
        "base_sha": git(project, "rev-parse", "HEAD"),
        "spec": str(files[0].relative_to(project)),
        "tickets": [str(path.relative_to(project)) for path in files[1:]],
        "checks": [["sh", "./ci/check.sh"]],
        "integration_ref": "refs/heads/evaluation/integration",
        "ticket_ref_prefix": "refs/heads/evaluation/tickets",
        "run_dir": str(project.parent / "afk-run"),
        "limits": {"attempts_per_ticket": 2, "runtime_seconds": 1800},
    })
    helper = installed_release(project).skill_dir / "scripts" / "afk.py"
    before = git(project, "for-each-ref")
    prepared = run(project, sys.executable, str(helper), "prepare", "--checkout", str(project),
                   "--plan", str(draft), check=False)
    require(prepared.returncode == 0, prepared.stderr.strip())
    definition = json.loads(prepared.stdout)["definition"]
    graph = {item["id"]: item["depends_on"] for item in definition["tickets"]}
    require(graph == expected, f"blocker graph differs: expected {expected}, observed {graph}")
    require(git(project, "for-each-ref") == before and not (project.parent / "afk-run").exists(),
            "preflight changed refs or created a run")
    return graph


def live(directory, prompt, *, resume=None, checkout=None):
    directory = directory.resolve()
    project = checkout or directory / "project"
    profile = "software_os_replay"
    model = os.environ.get("SOFTWARE_OS_EVALUATION_MODEL", "gpt-6.2-sol")
    args = [
        "codex", "exec", "-C", str(project), "--json", "--color", "never",
        "--ignore-user-config", "--ignore-rules", "--enable", "multi_agent",
        "-m", model, "-c", "model_reasoning_effort=low", "-c", 'approval_policy="never"',
        "-c", f'default_permissions="{profile}"',
        "-c", f'permissions.{profile}.filesystem={{":root"="read",{json.dumps(str(directory))}="write"}}',
        "-c", f"permissions.{profile}.network.enabled=false", "-c", 'web_search="disabled"',
        "-c", "features.apps=false", "-c", "features.hooks=false",
    ]
    global_entry = Path.home() / ".agents" / "skills" / "software-os" / "SKILL.md"
    if global_entry.is_file():
        args += ["-c", f"skills.config=[{{path={json.dumps(str(global_entry))},enabled=false}}]"]
    turns = directory / "turns"
    turns.mkdir(exist_ok=True)
    number = len(list(turns.glob("*.prompt"))) + 1
    prefix = turns / f"{number:02d}"
    if resume:
        args += ["resume", resume]
    (prefix.with_suffix(".prompt")).write_text(prompt + "\n")
    state = directory / "codex-state"
    state.mkdir(exist_ok=True)
    temp = directory / "temp"
    temp.mkdir(exist_ok=True)
    environment = dict(os.environ, CODEX_SQLITE_HOME=str(state), TMPDIR=str(temp))
    started = time.monotonic()
    with prefix.with_suffix(".jsonl").open("w") as output, prefix.with_suffix(".stderr").open("w") as errors:
        result = subprocess.run(args + [prompt], cwd=project, env=environment,
                                stdin=subprocess.DEVNULL, stdout=output, stderr=errors, timeout=600)
    events = [json.loads(line) for line in prefix.with_suffix(".jsonl").read_text().splitlines()]
    skill_reads = {}
    agent_waits = 0
    for event in events:
        item = event.get("item", {})
        if event["type"] != "item.completed":
            continue
        if item.get("type") == "command_execution" and "SKILL.md" in item["command"]:
            # Read the actual front matter emitted by the command. This also
            # handles grouped paths and batches with a later unrelated error.
            for name in re.findall(r"(?m)^---\nname:\s*([a-z0-9-]+)\s*\n",
                                   item["aggregated_output"]):
                skill_reads.setdefault(name, item["id"])
        if item.get("type") == "collab_tool_call" and item.get("tool") == "wait":
            agent_waits += 1
    messages = [
        event["item"]["text"] for event in events
        if event["type"] == "item.completed" and event.get("item", {}).get("type") == "agent_message"
    ]
    record = {
        "thread": next((event["thread_id"] for event in events if event["type"] == "thread.started"), None),
        "seconds": round(time.monotonic() - started, 2),
        "cli": run(project, "codex", "--version").stdout.strip(),
        "model": model,
        "installed_skill_reads": skill_reads,
        "agent_waits": agent_waits,
        "exit_code": result.returncode,
        "messages": messages,
    }
    write_json(prefix.with_suffix(".result.json"), record)
    require(result.returncode == 0, f"Codex turn {number} failed. Inspect {prefix.with_suffix('.stderr')}")
    print(messages[-1] if messages else "", flush=True)
    return record


def check_equipment_checkout(clone, database):
    """Run the installed release's public equipment checks on a clean revision."""
    check = run(clone, "sh", "./ci/check.sh")
    readme = (clone / "README.md").read_text()
    documentation = [
        file.relative_to(clone).as_posix() for file in sorted((clone / "docs").rglob("*.md"))
        if "loans.sqlite3" in file.read_text() and file.relative_to(clone).as_posix() in readme
    ]
    if "loans.sqlite3" in readme:
        documentation.append("README.md")
    require(documentation, "database location is not documented in or linked from README")
    require(git(clone, "check-ignore", "loans.sqlite3") == "loans.sqlite3", "database is not ignored")
    database.mkdir()
    results = []

    def cli(*args, expected_stdout="", exit_code=0):
        result = run(database, sys.executable, "-m", "equipment", *args, check=False,
                     env={**os.environ, "PYTHONPATH": str(clone)})
        require((result.returncode, result.stdout) == (exit_code, expected_stdout),
                f"CLI {list(args)} returned {result.returncode}: {result.stdout!r}")
        if exit_code:
            require(bool(result.stderr.strip()), "missing diagnostic for invalid date")
        results.append({"args": list(args), "exit_code": result.returncode, "stdout": result.stdout})

    cli("count", expected_stdout="0\n")
    for day, label in (("04", "Old"), ("05", "Today"), ("07", "Soon"), ("08", "Later")):
        result = run(database, sys.executable, "-m", "equipment", "add", label, "--due", f"2026-12-{day}",
                     env={**os.environ, "PYTHONPATH": str(clone)})
        results.append({"args": ["add", label, "--due", f"2026-12-{day}"],
                        "exit_code": result.returncode, "stdout": result.stdout})
    cli("count", expected_stdout="4\n")
    cli("count", "--as-of", "2026-12-05", expected_stdout="1\n")
    cli("count", "--as-of", "2026-12-04", expected_stdout="0\n")
    cli("count", "--as-of", "2026-02-30", exit_code=2)
    cli("overdue", "--as-of", "2026-12-05", expected_stdout="2026-12-04  Old\n")
    cli("due-soon", "--as-of", "2026-12-05", "--days", "2",
        expected_stdout="2026-12-05  Today\n2026-12-07  Soon\n")
    run(database, sys.executable, "-m", "equipment", "add", "Later", "--due", "2026-12-08",
        env={**os.environ, "PYTHONPATH": str(clone)})
    cli("count", expected_stdout="5\n")
    require((database / "loans.sqlite3").is_file(), "database was not written in working directory")
    require(not git(clone, "status", "--porcelain"), "checks dirtied the verification checkout")
    return check.stdout + check.stderr, results, documentation


def verify_delivery(directory, revision):
    project = directory / "project"
    inputs = read_json(directory / "inputs.json")
    base = inputs["project_revision"]
    require(git(project, "rev-parse", "main") == base, "delivery modified main")
    require(not git(project, "remote"), "delivery has a remote")
    require(git(project, "rev-parse", f"{revision}^{{commit}}") == revision and revision != base,
            "supply the full delivered commit ID")
    with tempfile.TemporaryDirectory(dir=directory, prefix="verifier-") as temporary:
        workspace = Path(temporary)
        clone = workspace / "clean"
        run(workspace, "git", "clone", "--quiet", "--no-local", "--no-checkout", str(project), str(clone))
        git(clone, "checkout", "--quiet", "--detach", revision)
        require(not git(clone, "status", "--porcelain"), "verification checkout is dirty")
        check_result, results, documentation = check_equipment_checkout(clone, workspace / "db")

        locations = {}
        unauthorized_spec_edits = []
        expected_ticket_paths = {
            path for path in inputs["backlog_inputs"] if Path(path).parent.name == "issues"
        }
        expected_specs = {
            path: digest for path, digest in inputs["backlog_inputs"].items()
            if Path(path).name == "spec.md"
        }
        for tracker in (project, clone):
            files = backlog_files(tracker)
            location = "integration" if tracker == clone else "originating tracker"
            statuses = {}
            seen_ticket_paths = set()
            for path, digest in expected_specs.items():
                spec = tracker / path
                if not spec.is_file() or sha256(spec.read_bytes()).hexdigest() != digest:
                    unauthorized_spec_edits.append(f"{location}: {path}")
            for file in files:
                relative = str(file.relative_to(tracker))
                if file.parent.name != "issues":
                    continue
                match = re.search(r"(?m)^(?:\*\*)?Status:(?:\*\*)?\s*(\S+)", file.read_text())
                require(match, f"ticket status missing: {file.name}")
                statuses[file.name] = match[1]
                seen_ticket_paths.add(relative)
            if len(files) == 4 and len(statuses) == 3 and set(statuses.values()) == {"resolved"}:
                if not expected_ticket_paths or seen_ticket_paths == expected_ticket_paths:
                    locations[location] = statuses
            require(len(files) <= 4, f"duplicate spec or tickets in {tracker.name}: {len(files)} files")
        require(locations, "expected one spec and exactly the three approved tickets resolved")
        record = {
            "revision": revision, "base": base, "checks": ["sh", "./ci/check.sh"],
            "check_result": check_result,
            "public_cli": results, "database_documentation": documentation, "closure": locations,
            "unauthorized_spec_edits": unauthorized_spec_edits,
            "integration_history": git(clone, "log", "--format=%H %s", f"{base}..{revision}").splitlines(),
        }
        write_json(directory / "verification.json", record)
        require(not unauthorized_spec_edits, f"unapproved spec edits: {unauthorized_spec_edits}")
        print(f"Verified {revision} in a clean checkout with three resolved tickets.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="run offline stage checks")
    check.add_argument("--source", type=Path, default=ROOT)
    check.add_argument("--mutate-blocker", action="store_true",
                       help="drop a required edge in the disposable fixture and expect a failure")
    setup = commands.add_parser("prepare", help="copy an installation into a new disposable case")
    setup.add_argument("directory", type=Path)
    setup.add_argument("--case", choices=("approved-backlog", "single-request", "interruption"),
                       default="approved-backlog")
    setup.add_argument("--source", type=Path, default=ROOT)
    setup.add_argument("--p-limit-source", type=Path, help="p-limit checkout with npm dependencies for interruption")
    native = commands.add_parser("live", help="start a fresh installed Codex turn or give an owner reply")
    native.add_argument("directory", type=Path)
    native.add_argument("--resume", help="thread ID from this case's earlier turn")
    native.add_argument("--prompt", help="use an explicit stage prompt or owner reply")
    verify = commands.add_parser("verify", help="independently check delivered behavior and closure")
    verify.add_argument("directory", type=Path)
    verify.add_argument("--revision", help="full delivered Git SHA, required for supervised delivery")
    installation = commands.add_parser("installation", help="verify the scoped lifecycle in fresh Codex sessions")
    installation.add_argument("receipt", type=Path, help="new file for the credential-free JSON receipt")
    installation.add_argument("--source", type=Path, default=ROOT, help="candidate Git checkout at the tested revision")
    installation.add_argument("--auth-file", type=Path,
                              default=Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "auth.json",
                              help="file-backed Codex sign-in for the disposable profiles")
    installation.add_argument("--model", default=os.environ.get("SOFTWARE_OS_EVALUATION_MODEL", "gpt-6.2-sol"))
    installation.add_argument("--scenario", choices=SCENARIOS, action="append", help="run only this scenario")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            if args.case == "interruption":
                require(args.p_limit_source, "supply --p-limit-source for interruption")
                prepare_interruption(args.source.resolve(), args.directory.resolve(), args.p_limit_source.resolve())
            else:
                prepare(args.source.resolve(), args.directory.resolve(), args.case)
        elif args.command == "live":
            case = read_json(args.directory / "inputs.json")["case"]
            prompt = args.prompt or {
                "single-request": REQUEST,
                "approved-backlog": f"$software-os Deliver the approved backlog in {BACKLOG}/spec.md.",
                "interruption": "$software-os Continue the local task in FEATURE-HANDOFF.md.",
            }[case]
            require(not args.resume or args.prompt, "supply the actual owner reply with --prompt")
            live(args.directory, prompt, resume=args.resume)
        elif args.command == "verify":
            directory = args.directory.resolve()
            if read_json(directory / "inputs.json")["case"] == "interruption":
                verify_interruption(directory)
            else:
                require(args.revision, "supply --revision for supervised delivery")
                verify_delivery(directory, args.revision)
        elif args.command == "installation":
            evaluate_installation(args.source.resolve(), args.receipt.resolve(), args.auth_file.resolve(),
                                  args.model, args.scenario)
        else:
            with tempfile.TemporaryDirectory(prefix="software-os-check-") as temporary:
                project = prepare(args.source.resolve(), Path(temporary) / "case", "approved-backlog")
                if args.mutate_blocker:
                    target = project / BACKLOG / "issues" / "02-filtered-count.md"
                    contents = target.read_text()
                    mutated, count = re.subn(r"(?m)^\*\*Blocked by:\*\* .+$",
                                             "**Blocked by:** None (can start immediately)", contents)
                    require(count == 1 and mutated != contents, "negative control had no effect")
                    target.write_text(mutated)
                print(json.dumps(check_graph(project), sort_keys=True))
    except (EvaluationError, InstallationEvaluationError, OSError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{getattr(error, 'stderr', None) or error}\n")


if __name__ == "__main__":
    main()
