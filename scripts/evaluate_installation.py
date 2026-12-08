"""Exercise public installation commands and fresh Codex sessions."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

from install_codex import LOCK_PATH, SKILL_PATH, VENDOR_PATH, tree_digest


PROBE = (
    "$software-os Report the installation release probe markers. Open each resolved SKILL.md with cat, "
    "writing the full absolute file path literally in the tool command. If Software OS is unavailable, "
    "say that it is unavailable."
)
EDITABLE_PROBE = PROBE + " Include the editable reference and script markers, also using literal absolute paths."
DISCOVERY = (
    "$software-os Help me explore a possible app for volunteers to coordinate borrowed tools. "
    "There is no repository. Start discovery with one question for me and leave this directory untouched."
)
MARKER = re.compile(r"\bSOFTWARE-OS-RELEASE-(?:A|B|C|B-EDITED)-(?:ENTRY|TDD|REFERENCE|SCRIPT)\b")
RESOLVER_FIELDS = ("scope", "mode", "revision", "content_sha256", "upstream_revision")
SCRIPT = Path("scripts/install_codex.py")
REFERENCE = Path("references/installation-probe.md")
PROBE_SCRIPT = Path("scripts/installation_probe.py")
CODEX_OPTIONS = [
    "exec", "--json", "--color", "never", "--ignore-user-config", "--ignore-rules",
    "--skip-git-repo-check", "--ephemeral", "-c", 'model_reasoning_effort="low"',
    "-c", 'approval_policy="never"', "-c", 'sandbox_mode="read-only"', "-c", 'web_search="disabled"',
    "-c", "features.apps=false", "-c", "features.hooks=false",
]
SCENARIOS = {
    "project-first-removal": {"discovery": True},
    "global-first-removal": {"global_first": True},
    "project-upgrade": {"project_upgrade": True},
    "editable": {},
}


class InstallationEvaluationError(Exception):
    pass


class MissingToolRead(InstallationEvaluationError):
    pass


def require(condition, message):
    if not condition:
        raise InstallationEvaluationError(message)


def command(cwd, environment, *argv, check=True, timeout=120):
    return subprocess.run(
        argv, cwd=cwd, env=environment, stdin=subprocess.DEVNULL,
        capture_output=True, text=True, check=check, timeout=timeout,
    )


def git(cwd, environment, *argv):
    return command(cwd, environment, "git", *argv).stdout.strip()


def commit_fixture(cwd, environment, message):
    date = "2026-12-06T00:00:00Z"
    git(cwd, environment, "add", "--all")
    git(cwd, {**environment, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date},
        "-c", "user.name=Software OS Evaluation", "-c", "user.email=software-os@example.invalid",
        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
        "commit", "--quiet", "--allow-empty", "-m", message)
    return git(cwd, environment, "rev-parse", "HEAD")


def add_probe(path, text):
    original = path.read_text(encoding="utf-8")
    frontmatter, separator, body = original[4:].partition("\n---\n")
    require(original.startswith("---\n") and separator, f"Expected frontmatter at {path}")
    path.write_text(f"---\n{frontmatter}{separator}\n{text}\n{body}", encoding="utf-8")


def marker(version, part):
    return f"SOFTWARE-OS-RELEASE-{version}-{part}"


def clone(destination, source, environment):
    git(destination.parent, environment, "clone", "--quiet", "--no-local", "--", str(source), str(destination))
    git(destination, environment, "remote", "remove", "origin")


def prepare_sources(root, candidate, environment):
    sources, revisions = {}, {}
    for name in ("A", "B", "C"):
        source = root / name
        clone(source, candidate, environment)
        add_probe(
            source / SKILL_PATH / "SKILL.md",
            "## Installation release probe\n\n"
            f"Entry marker: `{marker(name, 'ENTRY')}`.\n\n"
            "For an installation release probe request, report the entry marker above. "
            "Use the launcher's `upstream_paths` to open the pinned `tdd/SKILL.md` as a stage "
            "and report the TDD marker you read there. For an editable probe, also open "
            "`references/installation-probe.md` and use Python to run "
            "`scripts/installation_probe.py`, both relative to this entry. Report each marker and stop. "
            "For other requests, follow the normal procedure below.\n",
        )
        (source / SKILL_PATH / REFERENCE).write_text(marker(name, "REFERENCE") + "\n", encoding="utf-8")
        (source / SKILL_PATH / PROBE_SCRIPT).write_text(
            f"print({marker(name, 'SCRIPT')!r})\n", encoding="utf-8",
        )
        lock_file = source / LOCK_PATH
        lock = json.loads(lock_file.read_text(encoding="utf-8"))
        tdd = source / VENDOR_PATH / lock["skills"]["tdd"]["path"]
        add_probe(tdd / "SKILL.md", f"TDD marker for the installation release probe: `{marker(name, 'TDD')}`.\n")
        lock["skills"]["tdd"]["sha256"] = tree_digest(tdd)
        lock_file.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
        revisions[name] = commit_fixture(source, environment, f"Installation evaluation fixture {name}")
        sources[name] = source
    return sources, revisions


def path_in_command(path, cwd, shell_command):
    for candidate in (path, path.resolve()):
        relative = os.path.relpath(candidate, cwd)
        for spelling in (str(candidate), relative, f"./{relative}"):
            if re.search(r"(?<![^\s\"'=&;(|])" + re.escape(spelling) + r"(?=$|[\s\"';&)|])", shell_command):
                return candidate
    return None


def tool_read(items, workspace, cwd, path, expected, label):
    marker_items = []
    for item in items:
        if expected not in item.get("aggregated_output", ""):
            continue
        read = path_in_command(path, cwd, item["command"])
        if read is not None and item.get("exit_code") == 0:
            return {"path": read.relative_to(workspace).as_posix(), "item": item["id"], "evidence": expected}
        marker_items.append({"item": item["id"], "exit_code": item.get("exit_code"),
                             "path_matches": read is not None})
    raise MissingToolRead(f"{label}: no successful Codex tool read of {path.name} with {expected}. "
                          f"Tool output with that evidence: {marker_items}")


def resolver_output(items, expected):
    for item in items:
        if "resolve.py" not in item["command"] or item.get("exit_code") != 0:
            continue
        for line in item.get("aggregated_output", "").splitlines():
            if line.startswith("{"):
                value = json.loads(line)
                if "entry" in value:
                    require(expected is not None, "Codex resolved an installation while status reports none")
                    for key in RESOLVER_FIELDS:
                        require(value.get(key) == expected[key], f"Codex resolver disagrees with status on {key}")
                    return value, item["id"]
    require(expected is None, "Codex did not run the managed resolver")
    return None, None


def verify_turn(result, workspace, cwd, status, entry_version, tdd_version, *, editable=False, discovery=False):
    events = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
    thread = next((event["thread_id"] for event in events if event["type"] == "thread.started"), None)
    label = f"{cwd.relative_to(workspace)} thread {thread}"
    require(result.returncode == 0 and thread, f"{label}: Codex exited with code {result.returncode}")
    items = [event["item"] for event in events if event["type"] == "item.completed"]
    commands = [item for item in items if item["type"] == "command_execution"]
    messages = [item["text"] for item in items if item["type"] == "agent_message"]
    require(messages, f"{label}: no Codex response")
    final = messages[-1]
    observed = set(MARKER.findall("\n".join(item.get("aggregated_output", "") for item in commands) + "\n" + final))
    active = status["effective"]
    resolved, resolver_item = resolver_output(commands, active)
    if active is None:
        require(not observed and re.search(r"\b(?:unavailable|not available|not installed|not loaded|"
                                            r"no .{0,40}skill|couldn.t find|could not find)\b", final, re.I),
                f"{label}: expected Codex to report that Software OS is unavailable")
        return {"thread": thread, "availability": "unavailable"}

    entry = Path(active["path"]) / "software-os" / "SKILL.md"
    stage = "grill-me" if discovery else "tdd"
    upstream = Path(active["path"]) / "software-os-upstream" / stage / "SKILL.md"
    require(Path(resolved["entry"]) == entry and Path(resolved["upstream_paths"][stage]) / "SKILL.md" == upstream,
            f"{label}: Codex resolved files from a generation other than the one reported by status")
    if discovery:
        targets = {
            "entry": (entry, "# Software OS"),
            "discovery": (entry.parent / "references/discovery.md", "## New-project discovery"),
            "idea-exploration": (entry.parent / "references/idea-exploration.md", "# Idea exploration"),
            stage: (upstream, "name: grill-me"),
        }
        require("?" in final, f"{label}: discovery did not return a question")
        require(not list(cwd.iterdir()), "Discovery changed the uninitialized target")
    else:
        targets = {"entry": (entry, marker(entry_version, "ENTRY")), stage: (upstream, marker(tdd_version, "TDD"))}
        if editable:
            targets.update({
                "reference": (entry.parent / REFERENCE, marker(entry_version, "REFERENCE")),
                "script": (entry.parent / PROBE_SCRIPT, marker(entry_version, "SCRIPT")),
            })
        expected = {evidence for _, evidence in targets.values()}
        require(observed == expected and set(MARKER.findall(final)) == expected,
                f"{label}: expected markers {sorted(expected)}, observed {sorted(observed)}; reply must report all markers")
    reads = {name: tool_read(commands, workspace, cwd, path, evidence, label)
             for name, (path, evidence) in targets.items()}
    return {"thread": thread, "resolver_item": resolver_item, "reads": reads,
            **({"asked_question": True, "target_empty": True} if discovery else {})}


class Scenario:
    def __init__(self, root, source, sources, revisions, environment, auth_file, codex, model):
        self.root = root
        self.sources = dict(sources)
        self.revisions = dict(revisions)
        self.codex = codex
        self.model = model
        self.status_installer = source / SCRIPT
        self.upstream_revision = json.loads((source / LOCK_PATH).read_text(encoding="utf-8"))["revision"]
        self.home = root / "home"
        self.codex_home = root / "profile"
        temporary = root / "tmp"
        for directory in (self.home, self.codex_home, temporary, root / "outside"):
            directory.mkdir(parents=True, mode=0o700)
        auth = self.codex_home / "auth.json"
        shutil.copyfile(auth_file, auth)
        auth.chmod(0o600)
        self.environment = {
            **environment, "HOME": str(self.home), "ZDOTDIR": str(self.home), "CODEX_HOME": str(self.codex_home),
            "CODEX_SQLITE_HOME": str(self.codex_home), "TMPDIR": str(temporary),
        }
        self.outside = root / "outside"
        self.projects = [root / "project", root / "other"]
        for project in self.projects:
            git(root, self.environment, "init", "--quiet", "--object-format=sha1", "-b", "main", str(project))
            commit_fixture(project, self.environment, "Installation evaluation project")
        self.nested = self.projects[0] / "nested" / "child"
        self.nested.mkdir(parents=True)
        self.transitions = []

    def install(self, source, cwd, *args):
        installer = self.sources[source] / SCRIPT
        command(cwd, self.environment, sys.executable, "-B", str(installer), *args)
        return {"working_directory": cwd.relative_to(self.root).as_posix(),
                "source": source, "argv": ["python3", "-B", str(SCRIPT), *args]}

    def status(self, cwd):
        result = command(cwd, self.environment, sys.executable, "-B", str(self.status_installer), "status", "--json")
        return json.loads(result.stdout)

    def native(self, cwd, status, name, *, editable=False, discovery=False):
        entry_version, tdd_version = ("B-EDITED", "B") if name == "B-EDITED" else (name, name)
        prompt = DISCOVERY if discovery else (EDITABLE_PROBE if editable else PROBE)
        def observe():
            result = command(cwd, self.environment, self.codex, *CODEX_OPTIONS, "-C", str(cwd), "-m", self.model,
                             prompt, check=False, timeout=300)
            return verify_turn(result, self.root, cwd, status, entry_version, tdd_version,
                               editable=editable, discovery=discovery)

        try:
            return observe()
        except MissingToolRead as error:
            print(f"Repeating an observation with incomplete path evidence. {error}", flush=True)
            return {**observe(), "unverified_observation": str(error)}

    def normalize(self, status):
        return {
            key: ({field: Path(value).relative_to(self.root).as_posix()
                   if field == "path" else (os.path.relpath(value, self.root) if field == "source" else value)
                   for field, value in details.items()} if details is not None else None)
            for key, details in status.items()
        }

    def observe(self, action, project, other, *, discovery=False, editable=False):
        # Each expectation contains a marker version, a scope and the global fallback version.
        points = [(self.nested, project), (self.projects[1], other)]
        if discovery:
            points.append((self.outside, other))
        checks = []
        for cwd, (version, scope, fallback) in points:
            status = self.status(cwd)
            for key, expected, expected_scope in (("effective", version, scope), ("global_fallback", fallback, "global")):
                observed = status[key]
                if expected is None:
                    require(observed is None, f"{cwd}: {key} expected to be absent")
                    continue
                require(observed is not None and observed["revision"] == self.revisions[expected]
                        and observed["scope"] == expected_scope, f"{cwd}: {key} does not report {expected} {expected_scope}")
                mode = "editable" if editable and expected_scope == "project" else "stable"
                require(observed["mode"] == mode, f"{cwd}: {key} did not report {mode} mode")
                require(observed["upstream_revision"] == self.upstream_revision, f"{cwd}: upstream pin changed")
            checks.append((cwd, status, version))
        with ThreadPoolExecutor(max_workers=len(checks)) as pool:
            pending = [
                pool.submit(self.native, cwd, status, version,
                            editable=status["effective"] is not None and status["effective"]["mode"] == "editable",
                            discovery=cwd == self.outside)
                for cwd, status, version in checks
            ]
            observations = [turn.result() for turn in pending]
        self.transitions.append({
            "action": action,
            "observations": [{"working_directory": cwd.relative_to(self.root).as_posix(),
                              "expected_marker_version": version, "status": self.normalize(status), **observed}
                             for (cwd, status, version), observed in zip(checks, observations)],
        })
        print(f"{self.root.name}: verified {action}", flush=True)

    def stable(self, *, global_first=False, project_upgrade=False, discovery=False):
        ga, gc = ("A", "global", None), ("C", "global", None)
        pb_a, pb_c = ("B", "project", "A"), ("B", "project", "C")
        absent = (None, None, None)
        self.observe(self.install("A", self.outside, "install", "--global"), ga, ga, discovery=discovery)
        self.observe(self.install("B", self.nested, "install", "--project"), pb_a, ga)
        if project_upgrade:
            self.observe(self.install("C", self.nested, "upgrade", "--project"), ("C", "project", "A"), ga)
            return
        self.observe(self.install("C", self.outside, "upgrade", "--global"), pb_c, gc)
        if global_first:
            self.observe(self.install("C", self.outside, "uninstall", "--global"), ("B", "project", None), absent)
            self.observe(self.install("B", self.nested, "uninstall", "--project"), absent, absent)
        else:
            self.observe(self.install("B", self.nested, "uninstall", "--project"), gc, gc)

    def editable(self):
        global_b = ("B", "global", None)
        stable_source = self.sources["B"]
        self.observe(self.install("B", self.outside, "install", "--global"), global_b, global_b)
        self.sources["editable"] = self.root / "editable-source"
        editable_source = self.sources["editable"]
        clone(editable_source, stable_source, self.environment)
        self.observe(self.install("editable", self.nested, "install", "--project", "--editable"),
                     ("B", "project", "B"), global_b, editable=True)
        initial = self.status(self.nested)["effective"]
        require(initial["mode"] == "editable" and Path(initial["source"]) == editable_source,
                "Editable status did not report the expected checkout")
        for relative, part in ((Path("SKILL.md"), "ENTRY"), (REFERENCE, "REFERENCE"), (PROBE_SCRIPT, "SCRIPT")):
            file = editable_source / SKILL_PATH / relative
            before = file.read_text(encoding="utf-8")
            after = before.replace(marker("B", part), marker("B-EDITED", part))
            require(before != after, f"Editable source change did not update {relative}")
            file.write_text(after, encoding="utf-8")
        self.revisions["B-EDITED"] = self.revisions["B"]
        self.observe("Edit the source entry, reference, and script with the same Git revision",
                     ("B-EDITED", "project", "B"), global_b, editable=True)
        edited = self.status(self.nested)["effective"]
        require(edited["path"] == initial["path"] and edited["content_sha256"] != initial["content_sha256"],
                "Editable status did not reflect the source edit within the active generation")
        self.revisions["B-EDITED"] = commit_fixture(editable_source, self.environment, "Edit the installation probe")
        self.observe(self.install("editable", self.nested, "upgrade", "--project"),
                     ("B-EDITED", "project", "B"), global_b, editable=True)
        upgraded = self.status(self.nested)["effective"]
        require(upgraded["path"] == edited["path"] and upgraded["content_sha256"] == edited["content_sha256"],
                "Editable upgrade did not preserve the generation and content identity")
        self.observe(self.install("editable", self.nested, "uninstall", "--project"), global_b, global_b)
        require(git(editable_source, self.environment, "rev-parse", "HEAD") == self.revisions["B-EDITED"]
                and not git(editable_source, self.environment, "status", "--porcelain"),
                "Editable uninstall changed the source checkout")


def evaluate_installation(source, receipt, auth_file, model, scenarios):
    codex = shutil.which("codex")
    require(codex is not None, "The Codex CLI is required")
    require(auth_file.is_file(), "No Codex file-backed sign-in was found. Supply its path with --auth-file.")
    require(not receipt.exists(), f"Receipt already exists at {receipt}")
    environment = {"PATH": os.environ["PATH"], "LANG": "en_US.UTF-8", "GIT_CONFIG_NOSYSTEM": "1"}
    with tempfile.TemporaryDirectory(prefix="software-os-lifecycle-") as directory:
        root = Path(directory).resolve()
        environment.update({"HOME": str(root), "ZDOTDIR": str(root), "TMPDIR": str(root)})
        status_source = root / "status"
        clone(status_source, source, environment)
        revision = git(status_source, environment, "rev-parse", "HEAD")
        sources, revisions = prepare_sources(root, status_source, environment)
        version = command(root, environment, codex, "--version").stdout.strip()
        names = tuple(dict.fromkeys(scenarios or SCENARIOS))

        def run_case(name):
            case = Scenario(root / name, status_source, sources, revisions, environment, auth_file, codex, model)
            if name == "editable":
                case.editable()
            else:
                case.stable(**SCENARIOS[name])
            return case.transitions

        with ThreadPoolExecutor(max_workers=len(names)) as pool:
            pending = {name: pool.submit(run_case, name) for name in names}
            results = {name: task.result() for name, task in pending.items()}
        record = {
            "software_os_revision": revision, "fixture_revisions": revisions, "codex_cli": version, "model": model,
            "python": platform.python_version(), "platform": f"{platform.system()} {platform.machine()}",
            "git": git(root, environment, "--version"), "codex_options": CODEX_OPTIONS,
            "prompts": {"probe": PROBE, "editable": EDITABLE_PROBE, "discovery": DISCOVERY},
            "cases": results,
        }
    with receipt.open("x", encoding="utf-8") as output:
        json.dump(record, output, indent=2)
        output.write("\n")
    print(f"Verified the installation lifecycle in Codex. Receipt at {receipt}", flush=True)
