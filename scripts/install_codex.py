"""Install Software OS and its pinned local skills for Codex."""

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
from uuid import uuid4


LOCK_PATH = Path("vendor/mattpocock-skills.lock.json")
VENDOR_PATH = Path("vendor/mattpocock-skills")
SKILL_PATH = Path("skills/software-os")
SKILL_NAME = "software-os"
SOURCE = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    sys.dont_write_bytecode = True
sys.path.insert(0, str(SOURCE / SKILL_PATH / "scripts"))
from installation import (  # noqa: E402
    CURRENT_NAME, RELEASES_NAME, RECORD_NAME, InstallationError,
    effective_installation, managed_root, project_root, read_generation, read_installation, relative_path,
    valid_lock,
)


class InstallError(Exception):
    pass


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def tree_files(directory, ignore_cache=False):
    for path in directory.rglob("*"):
        relative = path.relative_to(directory)
        if ignore_cache and "__pycache__" in relative.parts:
            continue
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise InstallError(f"Expected a regular skill file or directory at {path}")
        if path.is_file():
            yield relative, path


def json_digest(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def tree_digest(directory, ignore_cache=False):
    return json_digest({relative.as_posix(): digest(path)
                        for relative, path in tree_files(directory, ignore_cache)})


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


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InstallError(f"Duplicate upstream lock field {key!r}")
        result[key] = value
    return result


def bundle_path(root, relative):
    if not relative_path(relative):
        raise InstallError(f"Invalid bundle path {relative!r} under {root}")
    destination = root / relative
    if destination.resolve() != destination:
        raise InstallError(f"Expected a regular bundle path at {destination}")
    return destination


def load_lock(path):
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    except ValueError as error:
        raise InstallError(f"Invalid upstream lock at {path}: {error}") from error
    if not valid_lock(manifest):
        raise InstallError(f"Invalid upstream lock at {path}")
    return manifest


def load_bundle(source, skill_root):
    source = source.resolve()
    manifest = load_lock(bundle_path(source, LOCK_PATH.as_posix()))
    vendor = bundle_path(source, VENDOR_PATH.as_posix())
    license_info = manifest["license"]
    license_path = bundle_path(vendor, license_info.get("path"))
    if not license_path.is_file() or digest(license_path) != license_info["sha256"]:
        raise InstallError(f"Pinned upstream license differs at {license_path}")

    software_os = bundle_path(source, SKILL_PATH.as_posix())
    software_os_digest = tree_digest(software_os, True)
    if skill_name(software_os) != SKILL_NAME:
        raise InstallError(f"Expected the {SKILL_NAME} skill at {software_os}")
    bundle = {
        SKILL_NAME: (software_os, skill_root / SKILL_NAME, software_os_digest),
    }
    upstream_root = skill_root / "software-os-upstream"
    for name, skill in manifest["skills"].items():
        path = bundle_path(vendor, skill.get("path"))
        if tree_digest(path) != skill["sha256"] or skill_name(path) != name:
            raise InstallError(f"Pinned upstream skill {name!r} differs at {path}")
        bundle[name] = (path, upstream_root / name, skill["sha256"])
    return bundle, license_path, manifest


def source_revision(source):
    # Exports produced by upstream review have no .git metadata of their own.
    if not (source / ".git").exists():
        return None
    result = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD^{commit}"], cwd=source,
        capture_output=True, text=True, check=False,
        env={key: value for key, value in os.environ.items() if not key.startswith("GIT_")},
    )
    revision = result.stdout.strip()
    if result.returncode or not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", revision):
        raise InstallError(f"Cannot determine the Software OS Git revision at {source}")
    return revision


def file_identity(path):
    return {"sha256": digest(path), "executable": bool(path.stat().st_mode & 0o111)}


def bundle_inventory(root, bundle, license_path, license_target):
    files = {license_target.relative_to(root).as_posix(): file_identity(license_path)}
    for name, (source, target, _) in bundle.items():
        for relative, path in tree_files(source, ignore_cache=name == SKILL_NAME):
            files[(target / relative).relative_to(root).as_posix()] = file_identity(path)
    return files


def stage_stable_bundle(source, staging, scope):
    revision = source_revision(source)
    bundle, license_path, lock = load_bundle(source, staging)
    license_target = staging / "software-os-upstream" / "LICENSE"
    files = bundle_inventory(staging, bundle, license_path, license_target)
    installed = {}
    for name, (path, target, expected) in bundle.items():
        ignore_cache = name == SKILL_NAME
        ignore = shutil.ignore_patterns("__pycache__") if ignore_cache else None
        shutil.copytree(path, target, symlinks=True, ignore=ignore)
        if tree_digest(target, ignore_cache) != expected:
            raise InstallError(f"Skill {name!r} changed while preparing the installation")
        installed[name] = (target, target, expected)
    shutil.copy2(license_path, license_target, follow_symlinks=False)
    if (license_target.is_symlink() or digest(license_target) != lock["license"]["sha256"]
            or bundle_inventory(staging, installed, license_target, license_target) != files
            or source_revision(source) != revision):
        raise InstallError("The Software OS source changed while preparing the installation")

    return {
        "schema_version": 1,
        "scope": scope,
        "mode": "stable",
        "revision": revision,
        "lock": lock,
        "paths": {name: target.relative_to(staging).as_posix()
                  for name, (_, target, _) in bundle.items()},
        "license": license_target.relative_to(staging).as_posix(),
        "owned_files": files,
    }


def ensure_directory(path):
    if path.resolve() != path or (path.exists() and not path.is_dir()):
        raise InstallError(f"Installation directory is occupied at {path}")
    path.mkdir(parents=True, exist_ok=True)


def launcher_directory(root):
    return root.parent / "skills" / "software-os-managed"


def stage_launcher(source, release):
    staging = release / "launcher"
    staging.mkdir()
    shutil.copy2(bundle_path(source, "scripts/codex_launcher.md"), staging / "SKILL.md")
    if skill_name(staging) != SKILL_NAME:
        raise InstallError("The launcher must declare the software-os skill name")
    shutil.copy2(release / "software-os/scripts/installation.py", staging / "resolve.py")
    return {f"launcher/{path}": info for path, info in file_inventory(staging).items()}


def file_inventory(directory, *, exclude=()):
    return {relative.as_posix(): file_identity(path)
            for relative, path in tree_files(directory, ignore_cache=True)
            if relative.as_posix() not in exclude}


def stage_stable_installation(source, staging, scope):
    release = staging / "release"
    release.mkdir()
    record = stage_stable_bundle(source, release, scope)
    record["owned_files"].update(stage_launcher(source, release))
    record["content_sha256"] = json_digest({
        "lock": record["lock"], "files": record["owned_files"],
    })
    (release / RECORD_NAME).write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return read_generation(release, scope)


def launcher_link(root):
    return Path(os.path.relpath(root / CURRENT_NAME / "launcher", launcher_directory(root).parent))


def ensure_launcher(root):
    target = launcher_directory(root)
    ensure_directory(target.parent)
    destination = launcher_link(root)
    if target.is_symlink() and Path(os.readlink(target)) == destination:
        return
    if target.exists() or target.is_symlink():
        raise InstallError(f"Managed launcher path is occupied at {target}")
    target.symlink_to(destination, target_is_directory=True)


def install_stable(source, directory, scope):
    root = managed_root(scope, directory)
    if root is None:
        raise InstallError("Run the installer from inside the target Git worktree")
    ensure_directory(root)
    releases = root / RELEASES_NAME
    ensure_directory(releases)
    current = read_installation(root, scope)
    with tempfile.TemporaryDirectory(prefix=".install-", dir=root) as temporary:
        candidate = stage_stable_installation(source, Path(temporary), scope)
        expected = candidate.record
        if current is not None:
            if current.record != expected:
                raise InstallError(f"A different Software OS version is installed at {root}. Use upgrade.")
            if file_inventory(current.root, exclude=(RECORD_NAME,)) != expected["owned_files"]:
                raise InstallError(f"Installed Software OS files differ at {current.root}")
            ensure_launcher(root)
            return current, False

        ensure_launcher(root)
        release = releases / uuid4().hex
        candidate.root.rename(release)
        (root / CURRENT_NAME).symlink_to(release.relative_to(root), target_is_directory=True)
        return read_generation(release, scope), True


def install_legacy_editable(source, directory):
    root = project_root(directory)
    if root is None:
        raise InstallError("Run the installer from inside the target Git worktree")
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
        target.symlink_to(path, target_is_directory=True)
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


def parse_args(argv):
    if argv == []:
        argv = ["install", "--project"]
    elif argv == ["--link"]:
        argv = ["install", "--project", "--editable"]
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="With no arguments, install a project copy. --link installs an editable project copy.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    install_command = commands.add_parser("install", help="install Software OS from this checkout")
    status_command = commands.add_parser("status", help="show the effective installation and global fallback")
    for command in (install_command, status_command):
        scopes = command.add_mutually_exclusive_group(required=command is install_command)
        scopes.add_argument("--global", dest="scope", action="store_const", const="global",
                            help="select the user-wide installation")
        scopes.add_argument("--project", dest="scope", action="store_const", const="project",
                            help="select the current Git worktree")
    install_command.add_argument("--editable", action="store_true", help="follow a development checkout")
    status_command.add_argument("--json", action="store_true", help="emit machine-readable status")
    args = parser.parse_args(argv)
    if args.command == "install" and args.editable and args.scope == "global":
        install_command.error("--editable requires --project")
    return args


def describe_installation(installation):
    if installation is None:
        return None
    record = installation.record
    description = {
        "scope": record["scope"],
        "mode": record["mode"],
        "path": str(installation.root),
        "revision": record["revision"],
        "content_sha256": record["content_sha256"],
        "upstream_revision": record["lock"]["revision"],
    }
    if "source" in record:
        description["source"] = record["source"]
    return description


def print_installation(label, details):
    if details is None:
        print(f"{label} is absent.")
        return
    print(f"{label} is {details['scope']} {details['mode']} at {details['path']}.")
    revision = details["revision"] or "unavailable (source export)"
    print(f"  Software OS revision {revision}")
    print(f"  Bundle content SHA-256 {details['content_sha256']}")
    print(f"  Upstream revision {details['upstream_revision']}")
    if "source" in details:
        print(f"  Source checkout {details['source']}")


def status(directory, scope, json_output):
    fallback = None
    if scope:
        root = managed_root(scope, directory)
        active = read_installation(root, scope) if root is not None else None
    else:
        active = effective_installation(directory)
        if active is not None and active.record["scope"] == "project":
            fallback = read_installation(managed_root("global", directory), "global")
    effective = describe_installation(active)
    global_fallback = describe_installation(fallback)
    if json_output:
        print(json.dumps({"effective": effective, "global_fallback": global_fallback}, indent=2))
    else:
        label = f"{scope.capitalize()} installation" if scope else "Effective installation"
        print_installation(label, effective)
        if effective is not None and effective["scope"] == "project" and scope is None:
            print_installation("Global fallback", global_fallback)


def main():
    args = parse_args(sys.argv[1:])
    directory = Path.cwd().resolve()
    try:
        if args.command == "status":
            status(directory, args.scope, args.json)
        elif args.editable:
            install_legacy_editable(SOURCE, directory)
        else:
            installation, created = install_stable(SOURCE, directory, args.scope)
            label = "New installation" if created else "Existing installation"
            print_installation(label, describe_installation(installation))
    except (InstallError, InstallationError, OSError, RuntimeError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
