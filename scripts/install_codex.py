"""Install Software OS and its pinned local skills for one Codex project."""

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


class InstallError(Exception):
    pass


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def tree_digest(directory, ignore_cache=False):
    files = {}
    for path in directory.rglob("*"):
        relative = path.relative_to(directory)
        if ignore_cache and "__pycache__" in relative.parts:
            continue
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise InstallError(f"Expected a regular skill file or directory at {path}")
        if path.is_file():
            files[relative.as_posix()] = digest(path)
    return sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def skill_directories(directory, ancestors=()):
    if not directory.is_dir():
        return
    destination = directory.resolve()
    if destination in ancestors:
        return
    if (directory / "SKILL.md").is_file():
        yield directory
        return
    for child in sorted(directory.iterdir()):
        if not child.name.startswith("."):
            yield from skill_directories(child, (*ancestors, destination))


def skill_name(directory):
    return skill_document_name((directory / "SKILL.md").read_bytes())


def skill_document_name(content):
    lines = content.decode("utf-8", errors="replace").splitlines()
    if lines and lines[0] == "---":
        for line in lines[1:]:
            if line == "---":
                break
            match = re.fullmatch(
                r"""(["']?)name\1:[ \t]+(["']?)([a-z0-9-]+)\2(?:[ \t]+#.*)?[ \t]*""", line
            )
            if match:
                return match[3]
    return None


def project_root(directory):
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=directory,
        capture_output=True, check=False,
    )
    if result.returncode:
        raise InstallError("Run the installer from inside the target Git worktree")
    root = Path(os.fsdecode(result.stdout.removesuffix(b"\n"))).resolve()
    if not directory.is_relative_to(root):
        raise InstallError(f"Launch directory is outside the target Git worktree: {root}")
    return root


def discover(directory, root, names):
    codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    search_roots = []
    current = directory
    while True:
        search_roots.append(current / ".agents" / "skills")
        if current == root:
            break
        current = current.parent
    search_roots.extend((
        Path.home() / ".agents" / "skills",
        codex_home / "skills",
        Path("/etc/codex/skills"),
    ))

    discovered = {name: [] for name in names}
    for search_root in dict.fromkeys(search_roots):
        for skill in skill_directories(search_root):
            name = skill_name(skill)
            if name in discovered:
                discovered[name].append(skill)
    return discovered


def load_bundle(source, skill_root):
    manifest = json.loads((source / "vendor" / "mattpocock-skills.lock.json").read_text())
    vendor = source / "vendor" / "mattpocock-skills"
    license = manifest["license"]
    license_path = vendor / license["path"]
    if digest(license_path) != license["sha256"]:
        raise InstallError(f"Pinned upstream license differs at {license_path}")

    software_os = source / "skills" / "software-os"
    bundle = {
        "software-os": (software_os, skill_root / "software-os", tree_digest(software_os, True)),
    }
    upstream_root = skill_root / "software-os-upstream"
    for name, skill in manifest["skills"].items():
        path = vendor / skill["path"]
        if tree_digest(path) != skill["sha256"] or skill_name(path) != name:
            raise InstallError(f"Pinned upstream skill {name!r} differs at {path}")
        bundle[name] = (path, upstream_root / name, skill["sha256"])
    return bundle, license_path, manifest


def install(source, directory, link):
    root = project_root(directory)
    skill_root = root / ".agents" / "skills"
    bundle, license_path, manifest = load_bundle(source, skill_root)
    discovered = discover(directory, root, bundle)
    to_install = {}
    reused = {}

    for name, (path, target, expected) in bundle.items():
        matches = discovered[name]
        if len(matches) > 1:
            paths = ", ".join(str(candidate) for candidate in matches)
            raise InstallError(f"Multiple copies of skill {name!r} are discoverable: {paths}")
        if matches:
            candidate, = matches
            if tree_digest(candidate, ignore_cache=name == "software-os") != expected:
                raise InstallError(f"Skill {name!r} differs from the required bundle at {candidate}")
            reused[name] = candidate
        else:
            if target.exists() or target.is_symlink():
                raise InstallError(f"Install path for skill {name!r} is occupied: {target}")
            to_install[name] = (path, target)

    upstream_root = skill_root / "software-os-upstream"
    license_target = upstream_root / "LICENSE"
    if license_target.exists() or license_target.is_symlink():
        if not license_target.is_file() or digest(license_target) != digest(license_path):
            raise InstallError(f"Upstream license install path is occupied: {license_target}")

    for parent in (skill_root, upstream_root):
        if not parent.resolve().is_relative_to(root):
            raise InstallError(f"Install directory points outside the project: {parent}")
        if parent.exists() and not parent.is_dir():
            raise InstallError(f"Install directory is occupied: {parent}")
    resolution = upstream_root / "software-os-resolution.json"
    if resolution.is_symlink() or (resolution.exists() and not resolution.is_file()):
        raise InstallError(f"Upstream resolution path is occupied: {resolution}")
    if resolution.is_file():
        try:
            previous = json.loads(resolution.read_text(encoding="utf-8"))
        except ValueError as error:
            raise InstallError(f"Upstream resolution path is occupied: {resolution}") from error
        if (not isinstance(previous, dict) or previous.keys() != {"schema_version", "lock", "paths"}
                or previous["schema_version"] != 1 or not isinstance(previous["lock"], dict)
                or not isinstance(previous["paths"], dict)):
            raise InstallError(f"Upstream resolution path is occupied: {resolution}")
    upstream_root.mkdir(parents=True, exist_ok=True)
    if not license_target.exists():
        with license_target.open("xb") as installed_license:
            installed_license.write(license_path.read_bytes())

    for name, (path, target) in to_install.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        if link:
            target.symlink_to(path, target_is_directory=True)
        else:
            target.mkdir()
            try:
                ignore = shutil.ignore_patterns("__pycache__") if name == "software-os" else None
                shutil.copytree(path, target, dirs_exist_ok=True, ignore=ignore)
            except OSError:
                shutil.rmtree(target)
                raise
        print(f"Installed {name} at {target}")
    for name, path in reused.items():
        print(f"Using installed {name} at {path}")
    paths = {name: str(reused[name] if name in reused else bundle[name][1])
             for name in manifest["skills"]}
    record = {"schema_version": 1, "lock": manifest, "paths": paths}
    with tempfile.TemporaryDirectory(dir=upstream_root) as temporary:
        new_resolution = Path(temporary) / resolution.name
        new_resolution.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        new_resolution.replace(resolution)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--link", action="store_true", help="link to a Software OS development checkout")
    args = parser.parse_args()
    try:
        install(Path(__file__).resolve().parents[1], Path.cwd().resolve(), args.link)
    except (InstallError, OSError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
