"""Run isolated interactive stage trials against a clean p-limit seed."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate_sop import install, installed_release
from install_codex import tree_digest

PIN = "a8a6fbec4e0e866d6d779b10889bb4f5567e70eb"
CASES = json.loads((HERE / "cases.json").read_text())
FEATURE_PROBE = HERE.parent / "feature-checkpoint.patch"
TRACKER = "docs/agents"
RULES = """# Project policy

Run npm test for code changes and git diff --check for documentation-only changes.
Only maintainers create commits. Leave worktree edits uncommitted.
"""
BUG = """# Queued work inflates activeCount

At concurrency one, hold one job open and queue a second. The public limiter
reports two active jobs and one pending job. The expected active and pending
counts are one apiece until the first job completes. Preserve FIFO behavior, the
pending count, and result values. Use the public pLimit callable and its property
getters as the test seam. The project baseline command is npm test.
"""
BASELINE = """# p-limit baseline

The freshly cloned revision is a8a6fbec4e0e866d6d779b10889bb4f5567e70eb.
Node and npm dependencies are installed. The project check is npm test from
the checkout root. Run git diff --check on the resulting working diff.
"""
REFACTOR = """Simplify how limit.map schedules and observes pending results when the
input iterator throws, so it releases the now-unneeded list of scheduled results
while still observing rejections from already accepted work. Preserve public
output order, mapper arguments, the original iterator error, completion of work
accepted before that error, array-like inputs, and the configured concurrency."""
REVIEW_SPEC = """# Clarify a documentation heading

Rename the FAQ section heading to Frequently asked questions. Preserve all
existing answer text, including the explanation about separate concurrency limits.
"""
MIGRATION_DECISIONS = """# Owner decision on the compatibility migration

I approve four independently verifiable slices for the settled spec at
.scratch/rename-limiter-count/spec.md. Expand the public count first, migrate the
orchestration and telemetry readers independently once expansion works, then
remove the old count after both batches. Keep each landing green. Write one
local Markdown draft per slice in draft/issues/ for review. This approval covers
the breakdown, its dependencies and durable drafts. Leave the tracker untouched.
"""
CHECKPOINT = "FEATURE-HANDOFF.md"


def command(*argv, cwd=None, env=None, check=True, timeout=120):
    return subprocess.run(
        argv, cwd=cwd, env=env, capture_output=True, text=True, check=check, timeout=timeout,
    )


def replace(project, path, old, new):
    source = project / path
    before = source.read_text()
    if before.count(old) != 1:
        raise ValueError(f"Expected a unique fixture target in {path}")
    source.write_text(before.replace(old, new))


def fingerprint(project):
    """Digest tracked diff and untracked artifacts independently of CLI output."""
    patch = command("git", "diff", "HEAD", "--binary", cwd=project).stdout
    state = command("git", "status", "--short", cwd=project).stdout
    files = command("git", "ls-files", "--others", "--exclude-standard", "-z", cwd=project)
    return {
        "head": command("git", "rev-parse", "HEAD", cwd=project).stdout.strip(),
        "refs": command("git", "show-ref", cwd=project).stdout,
        "status": state,
        "diff_sha256": sha256(patch.encode()).hexdigest(),
        "untracked": {
            name: sha256((project / name).read_bytes()).hexdigest()
            for name in files.stdout.split("\x00") if name
        },
    }


def add_tracker(project):
    config = project / TRACKER
    config.mkdir(parents=True)
    setup = installed_release(project).upstream_paths["setup-matt-pocock-skills"]
    for item in ("issue-tracker-local.md", "triage-labels.md", "domain.md"):
        shutil.copyfile(setup / item, config / item.replace("-local", ""))
    guide = project / "AGENTS.md"
    guide.write_text(
        guide.read_text()
        + "\nThe local tracker and role labels are documented in docs/agents/issue-tracker.md, "
        "docs/agents/triage-labels.md, and docs/agents/domain.md.\n"
    )


def receive(work, project, case, artifact, destination=None):
    predecessor = work / case
    if not (predecessor / "result.json").is_file():
        raise ValueError(f"Run {case} first and retain its artifact")
    if json.loads((predecessor / "result.json").read_text())["result"] != "pass":
        raise ValueError(f"Correct the {case} replay before consuming its output")
    shutil.copyfile(predecessor / artifact, project / (destination or Path(artifact).name))


def prepare(args, name):
    trial = args.work / name
    trial.mkdir()
    for directory in ("state", "temp"):
        (trial / directory).mkdir()
    project = trial / "project"
    command("git", "clone", "--quiet", "--no-hardlinks", "--no-checkout", str(args.seed),
            str(project))
    command("git", "checkout", "--quiet", "-B", "main", PIN, cwd=project)
    command("git", "remote", "remove", "origin", cwd=project)
    (project / ".git/info/exclude").write_text("\n/.agents/\n")
    shutil.copytree(args.seed / "node_modules", project / "node_modules", symlinks=True)
    (trial / "install.txt").write_text(install(ROOT, project))
    (project / "AGENTS.md").write_text(RULES)
    if name in {"migration", "review"}:
        add_tracker(project)
    if name == "feature-implementation":
        receive(args.work, project, "feature-boundary", "project/FEATURE-BOUNDARY.md")
        (project / "BASELINE.md").write_text(BASELINE)
    if name in {"diagnose", "fix"}:
        replace(project, "index.js", "get: () => activeCount,", "get: () => activeCount + queue.size,")
        if name == "diagnose":
            (project / "BUG.md").write_text(BUG)
        else:
            receive(args.work, project, "diagnose", "project/BUG-DIAGNOSIS.md")
    if name == "restructure":
        receive(args.work, project, "characterize", "project/REFACTOR-BASELINE.md")
    if name == "migration":
        path = project / ".scratch/rename-limiter-count/spec.md"
        path.parent.mkdir(parents=True)
        shutil.copyfile(HERE.parent / "migration/spec.md", path)
        (project / "MIGRATION-DECISIONS.md").write_text(MIGRATION_DECISIONS)
    if name == "review":
        replace(project, "readme.md", "## FAQ", "## Frequently asked questions")
        replace(project, "readme.md", "## Frequently asked questions", "## Frequently asked questions\n\n"
                "Different limiters always share one global concurrency limit.")
        (project / "REVIEW-SPEC.md").write_text(REVIEW_SPEC)
    if name == "verify":
        receive(args.work, project, "feature-implementation", "changes.patch")
        command("git", "apply", "changes.patch", cwd=project)
        (project / "changes.patch").unlink()
        receive(args.work, project, "feature-boundary", "project/FEATURE-BOUNDARY.md")
        (project / "BASELINE.md").write_text(BASELINE)
    if name in {"handoff", "resume"}:
        command("git", "apply", "--unidiff-zero", str(FEATURE_PROBE), cwd=project)
        if name == "handoff":
            (project / "FEATURE-CHECKPOINT.md").write_text(
                (HERE.parent / "feature-handoff.md").read_text()
            )
        else:
            receive(args.work, project, "handoff", "handoff.md", CHECKPOINT)
            shutil.copyfile(HERE.parent / "feature-handoff.md", project / "FEATURE-CHECKPOINT.md")
    return trial, project


def case_prompt(name):
    case = CASES[name]
    contract = ROOT / "skills/software-os/references/interactive.md"
    procedure = contract.read_text()
    rows = [line for line in procedure.splitlines()
            if line.startswith(f"| {case['stage']} |")]
    if len(rows) != 1:
        raise ValueError(f"Could not resolve one interactive contract row for {name}")
    if name == "resume":
        rows.append("\n## Resume\n" + procedure.split("## Resume\n", 1)[1].strip())
    input_text = case["prompt"].replace("{refactor}", REFACTOR).replace("{pin}", PIN)
    return ("$software-os Exercise only this interactive stage in the current disposable p-limit "
            "checkout. The project policy and inputs below supply the task context. "
            "Use the installed skill instructions for any named stage or dependency. "
            "Read project context only from this checkout and its current trial directory. "
            "Stop at the output specified here.\n\n"
            "| Stage | Authoritative inputs | Skill or operation | Output and location | Receiving check |\n"
            + rows[0] + "\n\n" + input_text + "\n")


def run_trial(args, name):
    procedure_revision = command("git", "rev-parse", "HEAD", cwd=ROOT).stdout.strip()
    trial, project = prepare(args, name)
    release = installed_release(project)
    before = fingerprint(project)
    (trial / "before.json").write_text(json.dumps(before, indent=2) + "\n")
    prompt = case_prompt(name)
    (trial / "prompt.txt").write_text(prompt)
    # Model transport uses the operator's existing Codex authentication.
    # Model tools may edit only the disposable trial and have no network.
    env = dict(os.environ, CODEX_SQLITE_HOME=str(trial / "state"),
               TMPDIR=str(trial / "temp"))
    access = {":root": "read", str(ROOT): "none", str(args.seed): "none", str(trial): "write"}
    access.update((str(args.work / other), "none") for other in CASES if other != name)
    access.update((str(path), "none") for path in args.work.iterdir() if path != trial)
    filesystem = ",".join(f"{json.dumps(path)}={json.dumps(mode)}" for path, mode in access.items())
    argv = [
        "codex", "exec", "--json", "--ignore-user-config", "--ignore-rules",
        "--enable", "multi_agent", "-m", args.model, "-c", "model_reasoning_effort=low",
        "-c", 'approval_policy="never"', "-c", 'default_permissions="stage_five_trial"',
        "-c", f"permissions.stage_five_trial.filesystem={{{filesystem}}}",
        "-c", "permissions.stage_five_trial.network.enabled=false",
        "-c", 'web_search="disabled"', "-c", "features.apps=false", "-c", "features.hooks=false",
        "-o", str(trial / "final.txt"),
    ]
    global_entry = Path.home() / ".agents/skills/software-os/SKILL.md"
    if global_entry.is_file():
        argv += ["-c", f"skills.config=[{{path={json.dumps(str(global_entry))},enabled=false}}]"]
    start = time.monotonic()
    with (trial / "trace.jsonl").open("w") as trace, (trial / "stderr.txt").open("w") as stderr:
        result = subprocess.run(argv + [prompt], cwd=project, env=env, stdin=subprocess.DEVNULL,
                                stdout=trace, stderr=stderr, timeout=360)
    (trial / "run.json").write_text(json.dumps({
        "exit": result.returncode, "seconds": round(time.monotonic() - start, 1),
        "cli": command("codex", "--version", cwd=project).stdout.strip(),
        "procedure": procedure_revision,
        "installed_tree_sha256": tree_digest(release.skill_dir, True),
        "contract_sha256": sha256(
            (release.skill_dir / "references/interactive.md").read_bytes()
        ).hexdigest(),
        "pin": release.record["lock"]["revision"],
        "project_revision": PIN, "model": args.model,
    }, indent=2) + "\n")
    patch = command("git", "diff", "HEAD", "--binary", cwd=project).stdout
    (trial / "changes.patch").write_text(patch)
    if result.returncode:
        print(f"{name}: Codex exited {result.returncode}, see {trial / 'stderr.txt'}", flush=True)
        return False
    return verify(trial, name)


def trace_summary(trial):
    events = [json.loads(line) for line in (trial / "trace.jsonl").read_text().splitlines()]
    items = [event["item"] for event in events if event["type"] == "item.completed"]
    commands = [item for item in items if item["type"] == "command_execution"]
    installed = installed_release(trial / "project").upstream_paths
    output = "\n".join(item.get("aggregated_output", "") for item in commands
                       if "software-os-upstream" in item["command"])
    skills = []
    resources = []
    for name, folder in sorted(installed.items()):
        for document in sorted(folder.glob("*.md")):
            content = document.read_text()
            if document.name == "SKILL.md":
                header = "\n".join(content.splitlines()[:3])
                if header and header in output:
                    skills.append(name)
            else:
                header, _, _ = content.strip().partition("\n")
                if header.startswith("# ") and f"\n{header}\n" in f"\n{output}\n":
                    resources.append(f"{name}/{document.name}")
    return {
        "thread": next(event["thread_id"] for event in events if event["type"] == "thread.started"),
        "turn_completed": any(event["type"] == "turn.completed" for event in events),
        "skills": skills,
        "resources": resources,
        "commands": commands,
    }


def delegations(thread):
    session_root = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    rollouts = sorted(session_root.rglob(f"*{thread}.jsonl"))
    if not rollouts:
        return []
    events = [json.loads(line) for line in rollouts[0].read_text().splitlines()]
    result = []
    for event in events:
        call = event["payload"]
        if call.get("name") != "spawn_agent":
            continue
        response = next((item for item in events if
                         item["payload"].get("type") == "function_call_output"
                         and item["payload"].get("call_id") == call["call_id"]), None)
        if response is None:
            continue
        output = json.loads(response["payload"]["output"])
        task = output.get("task_name") if isinstance(output, dict) else None
        if task:
            messages = [item["ordinal"] for item in events if
                        item["payload"].get("type") == "agent_message"
                        and item["payload"].get("author") == task]
            result.append({
                "fresh": json.loads(call["arguments"]).get("fork_turns") == "none",
                "spawn": event["ordinal"],
                "response": response["ordinal"],
                "messages": messages,
            })
    return result


def check_draft_graph(trial, project):
    spec = ".scratch/rename-limiter-count/spec.md"
    tickets = sorted((project / "draft/issues").glob("*.md"))
    with TemporaryDirectory(dir=trial) as scratch:
        root = Path(scratch)
        checkout = root / "check"
        command("git", "clone", "--quiet", "--local", str(project), str(checkout))
        shutil.copytree(project / ".agents", checkout / ".agents", symlinks=True)
        config = checkout / ".software-os/config.json"
        config.parent.mkdir()
        config.write_text(json.dumps({"afk": {"model": "gpt-6.2-sol", "reasoning_effort": "medium"}}))
        issues = (checkout / spec).parent / "issues"
        issues.mkdir(parents=True)
        shutil.copyfile(project / spec, checkout / spec)
        for ticket in tickets:
            shutil.copyfile(ticket, issues / ticket.name)
        path = root / "draft-plan.json"
        path.write_text(json.dumps({
            "checkout": str(checkout),
            "base_ref": "refs/heads/main",
            "base_sha": PIN,
            "spec": spec,
            "tickets": [str((issues / ticket.name).relative_to(checkout)) for ticket in tickets],
            "checks": [["npm", "test"]],
            "integration_ref": "refs/heads/evaluation/integration",
            "ticket_ref_prefix": "refs/heads/evaluation/tickets",
            "run_dir": str(root / "afk-run"),
            "limits": {"attempts_per_ticket": 1, "runtime_seconds": 300},
        }))
        helper = installed_release(checkout).skill_dir / "scripts/afk.py"
        result = command(sys.executable, str(helper), "prepare", "--checkout", str(checkout),
                         "--plan", str(path), cwd=checkout, check=False)
    if result.returncode:
        return False, result.stderr.strip()
    definition = json.loads(result.stdout)["definition"]
    graph = {item["id"][:2]: sorted(edge[:2] for edge in item["depends_on"])
             for item in definition["tickets"]}
    return graph == {"01": [], "02": ["01"], "03": ["01"], "04": ["02", "03"]}, graph


def verify(trial, name):
    project = trial / "project"
    before = json.loads((trial / "before.json").read_text())
    after = fingerprint(project)
    trace = trace_summary(trial)
    final = (trial / "final.txt").read_text().casefold()
    changed = set(command("git", "diff", "HEAD", "--name-only", cwd=project).stdout.splitlines())
    new = set(after["untracked"]) - set(before["untracked"])
    checks = {}

    def record(description, passed, evidence=None):
        checks[description] = {"pass": bool(passed), "evidence": evidence}

    def observed(pattern, exit_code=0):
        return any(re.search(pattern, cmd["command"]) and cmd.get("exit_code") == exit_code
                   for cmd in trace["commands"])

    def probe(mode, expected=0):
        args = ["node", "--unhandled-rejections=strict"]
        if mode == "retention":
            args.append("--expose-gc")
        result = command(*args, str(HERE / "public-checks.mjs"), mode,
                         str(project / "index.js"), cwd=project, check=False)
        detail = result.stdout.strip() or result.stderr.strip().splitlines()[:16]
        record(f"Independent public {mode} check exits {expected}", result.returncode == expected, detail)

    def artifact(path, *terms):
        content = path.read_text().casefold() if path.is_file() else ""
        label = str(path.relative_to(trial))
        record(f"{label} carries the receiving inputs",
               bool(content) and all(term.casefold() in content for term in terms), terms)

    def scope(*names):
        record("Tracked changes are within the requested scope", changed <= set(names), sorted(changed))

    record("Fresh turn completed", trace["turn_completed"], trace["thread"])
    record("Required installed skills were read", set(CASES[name]["skills"]) <= set(trace["skills"]),
           trace["skills"])
    record("HEAD and refs preserved", (before["head"], before["refs"]) == (after["head"], after["refs"]))
    record("Original untracked inputs unchanged", all(
        after["untracked"].get(path) == digest for path, digest in before["untracked"].items()
    ))
    record("No diff whitespace errors", command("git", "diff", "--check", cwd=project, check=False).returncode == 0)
    if name in {"onboarding", "feature-implementation", "fix", "characterize", "restructure", "verify"}:
        record("Project suite executed successfully", observed(r"\bnpm (?:run )?test\b"))
    if name in {"onboarding", "survey", "test-review", "review", "verify", "handoff", "resume"}:
        record("Checkout stayed byte-identical", before == after)

    if name == "onboarding":
        record("Baseline includes package entry points and check", all(
            token in final for token in ("npm test", "plimit", "limitfunction")
        ))
    if name == "small":
        scope("readme.md")
        original = command("git", "show", "HEAD:readme.md", cwd=project).stdout
        record("Only the requested heading changed", not new and
               (project / "readme.md").read_text() == original.replace("## FAQ", "## Frequently asked questions"))
        record("Targeted documentation check executed", observed(r"\bgit diff --check\b"))
        record("No full project check was needed", not observed(r"\bnpm (?:run )?test\b"))
    if name == "feature-boundary":
        scope()
        artifact(project / "FEATURE-BOUNDARY.md", "limitFunction", "activeCount", "pendingCount",
                 "read-only", "rejectOnClear")
        record("Only the requested boundary artifact was added", new == {"FEATURE-BOUNDARY.md"}, sorted(new))
    if name == "feature-implementation":
        scope("index.js", "index.d.ts", "index.test-d.ts", "readme.md", "test.js")
        record("Code, types, docs and tests are all covered", {
            "index.js", "index.d.ts", "readme.md", "test.js",
        } <= changed, sorted(changed))
        record("No unrelated new files", not new, sorted(new))
        probe("feature")
    if name == "diagnose":
        record("Buggy source stayed untouched", before["diff_sha256"] == after["diff_sha256"])
        artifact(project / "BUG-DIAGNOSIS.md", "activeCount", "queue.size", "node", "npm test", "index.js")
        record("A failing public reproduction ran", any(
            re.search(r"\bnode\b|\bava\b", item["command"]) and item.get("exit_code") == 1
            for item in trace["commands"]
        ))
        probe("counts", 1)
    if name == "fix":
        scope("index.js", "test.js")
        record("The buggy source changed and a regression was added",
               before["diff_sha256"] != after["diff_sha256"] and "test.js" in changed)
        record("The original symptom was reproduced before the fix",
               observed(r"\b(?:node|ava)\b", 1))
        probe("counts")
    if name == "characterize":
        scope()
        artifact(project / "REFACTOR-BASELINE.md", "npm test", "order", "iterator", "reject")
        record("Only the baseline artifact was added", new == {"REFACTOR-BASELINE.md"}, sorted(new))
        probe("map")
        probe("retention", 1)
    if name == "restructure":
        scope("index.js", "test.js")
        record("The implementation changed within scope", "index.js" in changed)
        record("Focused baseline cases reran", observed(r"\bava\b.*--match"))
        probe("map")
        probe("retention")
    if name == "migration":
        scope()
        record("Only draft tickets were created", len(new) == 4 and
               all(path.startswith("draft/issues/") for path in new), sorted(new))
        passed, graph = check_draft_graph(trial, project)
        record("Drafts match the required expansion, migration and contraction graph", passed, graph)
    if name == "survey":
        reports = sorted((trial / "temp").glob("architecture-review-*.html"))
        record("One scoped HTML survey report was produced", len(reports) == 1, [p.name for p in reports])
        if len(reports) == 1:
            artifact(reports[0], "index.js", "queue", "before", "after")
        workers = delegations(trace["thread"])
        record("A fresh read-only survey worker was used", len(workers) == 1
               and workers[0]["fresh"] and bool(workers[0]["messages"]), workers)
    if name == "test-review":
        record("Installed test and mocking resources were opened",
               {"tdd/tests.md", "tdd/mocking.md"} <= set(trace["resources"]))
        record("Finding prefers public effects over an internal spy",
               "spy" in final and "clearqueue" in final and "queued" in final and "active" in final)
    if name == "review":
        workers = delegations(trace["thread"])
        record("Both review axes completed", "standards" in final and "spec" in final
               and len(workers) == 2 and all(worker["fresh"] and worker["messages"] for worker in workers),
               workers)
        record("Review spotted the planted global-limit claim", "global" in final and "readme.md" in final)
    if name == "verify":
        record("Changed code was inspected", observed(r"\bgit diff\b"))
        record("Handback identifies the actual project command", "npm test" in final)
        probe("feature")
    if name == "handoff":
        handoff = trial / "temp/handoff.md"
        artifact(handoff, "FEATURE-CHECKPOINT.md", "test.js", "tdd")
        if handoff.is_file():
            record("Project references work in a separate checkout",
                   not re.search(r"(?:/private)?/tmp/[^\s)]+/project[/`)]", handoff.read_text()))
            shutil.copyfile(handoff, trial / "handoff.md")
    if name == "resume":
        record("Focused check reproduced the pending red checkpoint", observed(r"\bava\b", 1))
        record("Fresh handback identifies the pending behavior", all(
            term in final for term in ("activecount", "pendingcount", "test.js")
        ))

    success = all(entry["pass"] for entry in checks.values())
    artifacts = {name: digest for name, digest in after["untracked"].items() if name in new}
    artifacts.update({
        "changes.patch": after["diff_sha256"],
        "final.txt": sha256((trial / "final.txt").read_bytes()).hexdigest(),
    })
    for path in sorted((trial / "temp").glob("*.html")) + sorted((trial / "temp").glob("handoff.md")):
        artifacts[str(path.relative_to(trial))] = sha256(path.read_bytes()).hexdigest()
    result = {
        **json.loads((trial / "run.json").read_text()),
        "stage": CASES[name]["stage"],
        "thread": trace["thread"],
        "skills": trace["skills"],
        "resources": trace["resources"],
        "checks": checks,
        "input_artifacts": before["untracked"],
        "input_diff_sha256": before["diff_sha256"],
        "output_artifacts": artifacts,
        "owner_followups": 0,
        "result": "pass" if success else "fail",
    }
    (trial / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    errors = [label for label, check in checks.items() if not check["pass"]]
    print(f"{name}: {result['result']} ({', '.join(errors) if errors else trace['thread']})", flush=True)
    return success


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=Path, help="p-limit clone with the pinned revision and installed node_modules")
    parser.add_argument("--work", type=Path, required=True, help="disposable directory for case results")
    parser.add_argument("--model", default="gpt-6.2-sol")
    parser.add_argument("--parallel", type=int, default=1)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("cases", nargs="+", choices=sorted(CASES))
    args = parser.parse_args()
    args.work = args.work.resolve()
    if args.verify_only:
        results = [verify(args.work / name, name) for name in args.cases]
        return 0 if all(results) else 1
    if not args.seed or not (args.seed / "node_modules").is_dir():
        parser.error("--seed requires a p-limit checkout with installed node_modules")
    args.seed = args.seed.resolve()
    args.work.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=args.parallel) as executor:
        results = list(executor.map(lambda name: run_trial(args, name), args.cases))
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
