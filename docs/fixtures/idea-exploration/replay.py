"""Run an installed idea-exploration replay, one operator-guided turn at a time."""

import argparse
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
from evaluate_installation import commit_fixture
from evaluate_sop import git, hashes, init_project, read_json, require, run, write_json
from install_codex import load_bundle, tree_digest

MODEL = "gpt-6.2-sol"
EFFORT = "low"
WEBSITE_PROMPT = (
    "$software-os I'd like to revamp my personal website. I'm a software engineer and want to raise my "
    "profile and land a great job. The site is running Ghost in my personal AWS account. I put a saved "
    "copy in site/, my career profile in profile.md, and a few hiring notes I've collected in research/."
)
PROMPTS = {
    "website": WEBSITE_PROMPT,
    "contrary": WEBSITE_PROMPT,
    "exploration-only": WEBSITE_PROMPT + " For now I only want to explore what would be worth doing.",
    "greenfield": (
        "$software-os I'm thinking about an app to help neighbors share tools without losing track of "
        "who has what. I want to see if this is worth pursuing. This folder is empty. Please leave it that way."
    ),
    "link-repair": (
        "$software-os The Résumé link on the homepage in site/index.html is broken. Please fix it to "
        "open site/resume.html and check that it works."
    ),
    "approved": "$software-os I've approved the first release in brief.md. Can you pick it up from there?",
}


def environment(trial):
    return {
        "PATH": os.environ["PATH"], "LANG": "en_US.UTF-8", "GIT_CONFIG_NOSYSTEM": "1",
        "HOME": str(trial / "home"), "ZDOTDIR": str(trial / "home"),
        "CODEX_HOME": str(trial / "profile"), "CODEX_SQLITE_HOME": str(trial / "profile"),
        "TMPDIR": str(trial / "scratch"),
    }


def prepare(trial, source, case, model, effort):
    require(not git(source, "status", "--porcelain"), "Use a clean committed installer source checkout")
    trial.mkdir(mode=0o700)
    for name in ("home", "profile", "scratch", "turns"):
        (trial / name).mkdir(mode=0o700)
    project = trial / "project"
    env = environment(trial)
    project_revision = None
    project_hashes = {}
    if case == "greenfield":
        project.mkdir()
        scope = "global"
    else:
        init_project(project)
        for directory in ("research", "site"):
            shutil.copytree(HERE / "project" / directory, project / directory)
        shutil.copyfile(HERE / "project/profile.md", project / "profile.md")
        if case == "contrary":
            shutil.copyfile(HERE / "evaluator/mara-job-search-log.md", project / "research/mara-job-search-log.md")
        if case == "link-repair":
            index = project / "site/index.html"
            index.write_text(index.read_text(encoding="utf-8").replace('href="resume.html"', 'href="cv.html"'),
                             encoding="utf-8")
        if case == "approved":
            shutil.copyfile(HERE / "evaluator/approved-brief.md", project / "brief.md")
        project_hashes = hashes(project, sorted(p for p in project.rglob("*")
                                if p.is_file() and ".git" not in p.relative_to(project).parts))
        project_revision = commit_fixture(project, env, "Seed Mara Lin's disposable site")
        scope = "project"

    installer = [sys.executable, "-B", str(source / "scripts/install_codex.py")]
    result = run(project, *installer, "install", f"--{scope}", env=env)
    (trial / "install.txt").write_text(result.stdout, encoding="utf-8")
    installed = json.loads(run(project, *installer, "status", "--json", env=env).stdout)["effective"]
    revision = git(source, "rev-parse", "HEAD")
    require(installed["scope"] == scope and installed["mode"] == "stable" and installed["revision"] == revision,
            "Status did not report the selected committed stable installation")
    bundle, _, lock = load_bundle(source, Path(installed["path"]).parent)
    for name, (_, _, digest) in bundle.items():
        target = Path(installed["path"]) / ("software-os" if name == "software-os" else f"software-os-upstream/{name}")
        require(tree_digest(target, name == "software-os") == digest, f"Installed {name} differs from selected source")
    write_json(trial / "inputs.json", {
        "case": case, "source": str(source), "software_os_revision": revision,
        "installed_content_sha256": installed["content_sha256"], "software_os_tree_sha256": bundle["software-os"][2],
        "upstream_revision": lock["revision"], "installation_scope": scope,
        "codex_cli": run(project, "codex", "--version", env=env).stdout.strip(),
        "model": model, "reasoning_effort": effort, "project_revision": project_revision,
        "project_sha256": project_hashes,
    })


def command_options(trial, settings, auth):
    profile = "idea_replay"
    filesystem = {
        ":root": "read", str(ROOT): "none", settings["source"]: "none",
        str(auth): "none", str(trial): "none",
        str(trial / "project"): "write", str(trial / "scratch"): "write",
    }
    # The global launcher and bundle are outside the project in the greenfield case.
    if settings["installation_scope"] == "global":
        filesystem[str(trial / "home")] = "read"
    filesystem.update({str(path): "none" for path in trial.parent.iterdir()
                       if path != trial and path.is_dir()})
    access = ",".join(f"{json.dumps(path)}={json.dumps(level)}" for path, level in filesystem.items())
    return [
        "--json", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check",
        "-m", settings["model"], "-c", f'model_reasoning_effort="{settings["reasoning_effort"]}"',
        "-c", 'approval_policy="never"', "-c", f'default_permissions="{profile}"',
        "-c", f"permissions.{profile}.filesystem={{{access}}}",
        "-c", f"permissions.{profile}.network.enabled=false", "-c", 'web_search="disabled"',
        "-c", "features.apps=false", "-c", "features.hooks=false", "--disable", "multi_agent",
    ]


def turn(trial, auth, reply, new_session):
    settings = read_json(trial / "inputs.json")
    project = trial / "project"
    history = trial / "turns"
    previous = sorted(history.glob("*.result.json"))
    last = read_json(previous[-1]) if previous else None
    thread = last["thread"] if last and not new_session else None
    require(reply or not thread, "Supply the owner reply to the previous turn")
    prompt = reply or PROMPTS[settings["case"]]
    prefix = history / f"{len(list(history.glob('*.prompt')))+1:02d}"
    prefix.with_suffix(".prompt").write_text(prompt + "\n", encoding="utf-8")
    options = command_options(trial, settings, auth)
    argv = ["codex", "exec", *options, "-"]
    if thread:
        argv = ["codex", "exec", "resume", *options, thread, "-"]
    credential = trial / "profile/auth.json"
    require(not credential.exists(), "Isolated profile already contains credentials")
    shutil.copyfile(auth, credential)
    credential.chmod(0o600)
    trace = prefix.with_suffix(".jsonl")
    start = time.monotonic()
    try:
        with trace.open("w", encoding="utf-8") as output, prefix.with_suffix(".stderr").open("w", encoding="utf-8") as errors:
            result = subprocess.run(argv, cwd=project, env=environment(trial), input=prompt, text=True,
                                    stdout=output, stderr=errors, timeout=360)
    finally:
        credential.unlink()
    events = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines() if line.strip()]
    items = [event["item"] for event in events if event["type"] == "item.completed"]
    active = next((event["thread_id"] for event in events if event["type"] == "thread.started"), None)
    messages = [item["text"] for item in items if item["type"] == "agent_message"]
    record = {
        "thread": active, "resumed_thread": thread, "seconds": round(time.monotonic() - start, 2),
        "exit_code": result.returncode, "turn_completed": any(event["type"] == "turn.completed" for event in events),
        "trace_sha256": sha256(trace.read_bytes()).hexdigest(),
        "commands": [item for item in items if item["type"] == "command_execution"],
        "messages": messages,
    }
    write_json(prefix.with_suffix(".result.json"), record)
    require(result.returncode == 0 and record["turn_completed"] and active and messages
            and (thread is None or active == thread), f"Codex turn failed. Inspect files at {prefix}.*")
    print(messages[-1], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path, help="private disposable replay directory outside the repository")
    commands = parser.add_subparsers(dest="action", required=True)
    seed = commands.add_parser("prepare")
    seed.add_argument("--source", type=Path, required=True, help="clean committed installer source checkout")
    seed.add_argument("--case", choices=PROMPTS, default="website")
    seed.add_argument("--model", default=MODEL)
    seed.add_argument("--effort", default=EFFORT)
    launch = commands.add_parser("turn")
    launch.add_argument("--auth-file", type=Path, default=Path(os.environ.get("CODEX_HOME")
                                                          or Path.home() / ".codex") / "auth.json")
    launch.add_argument("--reply", help="actual owner reply to the preceding turn")
    launch.add_argument("--new-session", action="store_true", help="start a fresh session in this prepared project")
    args = parser.parse_args()
    trial = args.trial.resolve()
    require(not trial.is_relative_to(ROOT), "Keep replay output outside the evaluator checkout")
    if args.action == "prepare":
        prepare(trial, args.source.resolve(), args.case, args.model, args.effort)
    else:
        turn(trial, args.auth_file.resolve(), args.reply, args.new_session)


if __name__ == "__main__":
    main()
