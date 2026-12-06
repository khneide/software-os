"""Compare an immutable upstream revision with the current Software OS pin."""

import argparse
import difflib
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tempfile

from install_codex import InstallError, load_bundle, skill_document_name, tree_digest


ROOT = Path(__file__).resolve().parents[1]
LOCK = Path("vendor/mattpocock-skills.lock.json")
PACKAGE = Path("vendor/mattpocock-skills")
STAGES = {
    "intake": ("triage", "setup-matt-pocock-skills"),
    "discovery and specification": ("grill-me", "grill-with-docs", "to-spec"),
    "ticketing": ("to-tickets",),
    "supervised delivery": ("implement", "implement-spec"),
    "bounded AFK": ("tdd", "to-tickets", "setup-matt-pocock-skills"),
    "routine changes and handoff": (
        "diagnosing-bugs", "improve-codebase-architecture", "tdd", "code-review", "handoff",
    ),
    "bootstrap": ("grill-me", "to-spec", "to-tickets", "implement", "setup-matt-pocock-skills"),
    "retrospective": ("retro",),
}
TRACKERS = ("local", "github", "gitlab")


def git(*args, cwd=None):
    result = subprocess.run(["git", "--no-replace-objects", *args], cwd=cwd, capture_output=True)
    if result.returncode:
        raise InstallError(result.stderr.decode(errors="replace").strip())
    return result.stdout


class UpstreamTree:
    def __init__(self, repo, revision):
        self.repo = repo
        self.revision = git("rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}",
                            cwd=repo).decode().strip()
        listing = git("ls-tree", "-r", "-z", self.revision, "--", "skills", "LICENSE", cwd=repo)
        self.files = {}
        for item in listing.decode().split("\0"):
            if item:
                data, path = item.split("\t", 1)
                mode, _, oid = data.split()
                self.files[path] = (mode, oid)
        self.skills = {}
        for path in self.files:
            if not path.endswith("/SKILL.md") or self.files[path][0] not in ("100644", "100755"):
                continue
            name = skill_document_name(self.read(path))
            if name:
                self.skills.setdefault(name, []).append(str(PurePosixPath(path).parent))

    def read(self, path):
        mode, oid = self.files[path]
        if mode not in ("100644", "100755"):
            raise InstallError(f"Expected a regular upstream file at {path} ({mode})")
        return git("cat-file", "blob", oid, cwd=self.repo)

    def package_skill(self, path, package):
        destination = package / path
        for filename, (mode, _) in self.files.items():
            if filename.startswith(path + "/"):
                target = package / filename
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(self.read(filename))
                if mode == "100755":
                    target.chmod(0o755)
        return tree_digest(destination)


def dependency_closure(roots, graph):
    seen = set()
    pending = list(roots)
    while pending:
        name = pending.pop()
        if name not in seen:
            seen.add(name)
            pending.extend(graph.get(name, ()))
    return seen


def skill_references(content, known, current):
    # These are review leads. Prose may reference another skill without invoking it.
    mentions = re.findall(r'''[/$`"'\[]([a-z0-9]+(?:-[a-z0-9]+)*)\b''',
                          content.decode("utf-8", errors="replace"))
    return {name for name in mentions if name != current and name in known}


def guidance_references(directory, known, current):
    return set().union(*(
        skill_references(path.read_bytes(), known, current) for path in directory.rglob("*.md")
    ))


def diff_bytes(old, new, before, after):
    return "".join(difflib.unified_diff(
        old.decode("utf-8", errors="replace").splitlines(keepends=True),
        new.decode("utf-8", errors="replace").splitlines(keepends=True),
        fromfile=before, tofile=after,
    ))


def tracker_changes(source, lock, candidate, graph, project, tracker):
    setup = "setup-matt-pocock-skills"
    setup_path = lock["skills"][setup]["path"]
    setup_paths = candidate.skills.get(setup, [])
    old_package = source / PACKAGE
    filenames = {p.name for p in (old_package / setup_path).glob("issue-tracker-*.md")}
    if len(setup_paths) == 1:
        filenames.update(
            PurePosixPath(p).name for p in candidate.files
            if str(PurePosixPath(p).parent) == setup_paths[0]
            and PurePosixPath(p).match("issue-tracker-*.md")
        )
    templates = [(setup, name) for name in sorted(filenames | {"domain.md", "triage-labels.md"})]
    templates += [("to-tickets", "SKILL.md")]
    changes, local = {}, {}
    for name, filename in templates:
        old_path = old_package / lock["skills"][name]["path"] / filename
        new_path = graph.get(name, {}).get("path", "") + "/" + filename
        old = old_path.read_bytes() if old_path.is_file() else b""
        new = candidate.read(new_path) if new_path in candidate.files else b""
        if old != new:
            changes[filename if filename != "SKILL.md" else "to-tickets/SKILL.md"] = diff_bytes(
                old, new, f"pinned/{old_path.name}", f"candidate/{filename}",
            )
        if project and filename in (f"issue-tracker-{tracker}.md", "triage-labels.md", "domain.md"):
            configured = "issue-tracker.md" if filename.startswith("issue-tracker-") else filename
            relative = Path("docs/agents") / configured
            configured_path = project / relative
            if configured_path.is_file():
                current = configured_path.read_bytes()
                local[relative.as_posix()] = {
                    "project_delta": diff_bytes(old, current, f"pinned/{filename}", str(relative)),
                    "proposed_template_delta": diff_bytes(old, new, f"pinned/{filename}",
                                                         f"candidate/{filename}"),
                }
    return changes, local


def report_candidate(source, installed, tree, package, overrides, license_id, project, tracker):
    verified_tree = UpstreamTree(tree.repo, installed["revision"])
    old_graph = {name: info["requires"] for name, info in installed["skills"].items()}
    graph = {**old_graph, **overrides}
    selected = dependency_closure(installed["entry_points"], graph)
    missing = {name for name in selected if name not in tree.skills}
    names_by_path = {path: name for name, paths in tree.skills.items() for path in paths}
    git_changes = git("diff", "--name-status", "--find-renames", installed["revision"], tree.revision,
                      "--", cwd=tree.repo).decode().splitlines()
    for line in git_changes:
        kind, *paths = line.split("\t")
        if kind.startswith("R") and all(p.endswith("/SKILL.md") for p in paths):
            new = names_by_path.get(str(PurePosixPath(paths[1]).parent))
            if new:
                names_by_path[str(PurePosixPath(paths[0]).parent)] = new
    renames = {
        name: names_by_path[path] for name, paths in verified_tree.skills.items() for path in paths
        if path in names_by_path and names_by_path[path] != name
    }
    blockers = [f"Missing required skill: {name}" for name in sorted(missing)]
    unknown_overrides = set(overrides) - selected
    blockers.extend(f"Dependency override is outside the package: {n}" for n in sorted(unknown_overrides))
    package.mkdir()
    skills, reference_changes = {}, {}
    known = set(old_graph) | set(tree.skills) | set(verified_tree.skills)
    for name in sorted(selected - missing):
        paths = tree.skills[name]
        if len(paths) != 1:
            blockers.append(f"Ambiguous required skill {name}: {', '.join(paths)}")
            continue
        path, = paths
        try:
            skills[name] = {
                "path": path, "requires": graph.get(name, []),
                "sha256": tree.package_skill(path, package),
            }
            old_info = installed["skills"].get(name)
            before = guidance_references(source / PACKAGE / old_info["path"], known, name) if old_info else set()
            after = guidance_references(package / path, known, name)
            if before != after:
                reference_changes[name] = {
                    "added": sorted(after - before), "removed": sorted(before - after),
                    "not_packaged": sorted((after - before) - selected),
                }
        except InstallError as error:
            blockers.append(str(error))

    current_license = installed["license"]
    next_license = None
    if current_license["path"] in tree.files:
        license_bytes = tree.read(current_license["path"])
        next_license = {**current_license, "id": license_id or current_license["id"],
                        "sha256": sha256(license_bytes).hexdigest()}
        (package / next_license["path"]).write_bytes(license_bytes)
        if next_license["sha256"] != current_license["sha256"] and not license_id:
            blockers.append("License bytes changed. Review the license and supply its identifier.")
    else:
        blockers.append(f"Missing pinned license: {current_license['path']}")
    templates, local = tracker_changes(source, installed, tree, skills, project, tracker)
    old_skills = installed["skills"]
    changed = {name for name in set(skills) | set(old_skills) if old_skills.get(name) != skills.get(name)}
    if next_license != current_license:
        changed.update(selected)
    affected = [
        stage for stage, roots in STAGES.items()
        if (dependency_closure(roots, graph) | dependency_closure(roots, old_graph)) & changed
    ]
    candidate = {**installed, "revision": tree.revision, "license": next_license, "skills": skills}
    report = {
        "repository": installed["repository"], "verified_revision": installed["revision"],
        "candidate_revision": tree.revision, "upstream_changes": git_changes,
        "upstream_commits": git(
            "log", "--left-right", "--format=%m %H %s", f"{installed['revision']}...{tree.revision}",
            cwd=tree.repo,
        ).decode().splitlines(),
        "changed_skills": sorted(changed),
        "upstream_renamed_skills": renames,
        "moved_packaged_skills": {
            name: {"verified": old_skills[name]["path"], "candidate": skills[name]["path"]}
            for name in sorted(changed & old_skills.keys() & skills.keys())
            if old_skills[name]["path"] != skills[name]["path"]
        },
        "renamed_required_skills": {
            name: renames[name] for name in sorted(missing & renames.keys())
        },
        "missing_skills": sorted(missing),
        "missing_entry_points": sorted(missing & set(installed["entry_points"])),
        "changed_dependencies": {
            name: {"verified": old_graph.get(name), "candidate": skills.get(name, {}).get("requires")}
            for name in sorted(changed) if old_graph.get(name) != skills.get(name, {}).get("requires")
        },
        "reference_changes_for_review": reference_changes,
        "license": {"verified": current_license, "candidate": next_license},
        "tracker_template_diffs": templates,
        "project_configuration_diffs": local,
        "affected_stages": affected,
        "required_checks": (
            ["fast stage checks", "full installed supervised SOP", "bounded AFK failure and rollback replay"]
            if changed or candidate["revision"] != installed["revision"] else []
        ),
        "blockers": blockers,
    }
    return candidate, report


def export_source(source, output, package, lock):
    if output.is_relative_to(source):
        raise InstallError("Use a disposable candidate directory outside the source checkout")
    output.mkdir()
    try:
        for name in ("docs", "scripts", "skills", "tests"):
            shutil.copytree(source / name, output / name, ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("README.md", "SOFTWARE-OS.md"):
            shutil.copyfile(source / name, output / name)
        (output / "vendor").mkdir()
        shutil.copyfile(source / "vendor/.gitattributes", output / "vendor/.gitattributes")
        shutil.copytree(package, output / PACKAGE)
        (output / LOCK).write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
        load_bundle(output, output / ".agents/skills")
    except (OSError, InstallError):
        shutil.rmtree(output)
        raise


def dependency_overrides(path):
    if path is None:
        return {}
    graph = json.loads(path.read_text())
    if not isinstance(graph, dict) or any(
        not re.fullmatch(r"[a-z0-9-]+", name) or not isinstance(dependencies, list)
        or any(not isinstance(dep, str) or not re.fullmatch(r"[a-z0-9-]+", dep) for dep in dependencies)
        for name, dependencies in graph.items()
    ):
        raise InstallError("Expected a JSON object mapping skill names to arrays of skill names")
    return graph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT, help="Software OS baseline checkout")
    parser.add_argument("--upstream", type=Path, help="existing Git mirror with both upstream revisions")
    parser.add_argument("--revision", default="HEAD", help="candidate revision in the upstream repository")
    parser.add_argument("--output", type=Path, help="new directory for a disposable source with the candidate")
    parser.add_argument("--dependency-map", type=Path, help="reviewed dependency overrides as JSON")
    parser.add_argument("--license-id", help="reviewed license identifier when license bytes change")
    parser.add_argument("--project", type=Path, help="project whose existing setup files to compare")
    parser.add_argument("--tracker", choices=TRACKERS, help="the project's chosen issue tracker template")
    args = parser.parse_args()
    if bool(args.project) != bool(args.tracker):
        parser.error("--project and --tracker must be used together")

    source = args.source.resolve()
    try:
        _, _, installed = load_bundle(source, source / ".agents/skills")
        overrides = dependency_overrides(args.dependency_map)
        with tempfile.TemporaryDirectory(prefix="software-os-pin-") as temp:
            temporary = Path(temp)
            repo = args.upstream
            if repo is None:
                repo = temporary / "upstream.git"
                git("clone", "--bare", "--", installed["repository"], str(repo))
            tree = UpstreamTree(repo, args.revision)
            package = temporary / "package"
            lock, report = report_candidate(source, installed, tree, package, overrides,
                                            args.license_id, args.project, args.tracker)
            if args.output and not report["blockers"]:
                export_source(source, args.output.resolve(), package, lock)
        print(json.dumps(report, indent=2))
        return int(bool(report["blockers"]))
    except (InstallError, OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
