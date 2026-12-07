"""Install Software OS and its pinned local skills for Codex."""

import argparse
from dataclasses import dataclass, field
from hashlib import new as new_hash, sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Optional


LOCK_PATH = Path("vendor/mattpocock-skills.lock.json")
VENDOR_PATH = Path("vendor/mattpocock-skills")
SKILL_PATH = Path("skills/software-os")
SKILL_NAME = "software-os"
SOURCE = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    sys.dont_write_bytecode = True
sys.path.insert(0, str(SOURCE / SKILL_PATH / "scripts"))
import enrollment  # noqa: E402
from installation import (  # noqa: E402
    CURRENT_NAME, LEGACY_RESOLUTION, RELEASES_NAME, RECORD_NAME, InstallationError,
    effective_installation, git_environment, installation_version, json_digest, legacy_installation,
    managed_root, project_root, read_generation, read_installation, relative_path, source_revision, valid_lock,
)
from install_codex_lifecycle import (  # noqa: E402
    activate_installation, file_identity, installation_transaction, lock_scopes, record_text,
    recover_transactions, remove_installation,
)


class InstallError(Exception):
    pass


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def tree_files(directory, ignore_cache=False, exclude=()):
    for path in directory.rglob("*"):
        relative = path.relative_to(directory)
        if relative.as_posix() in exclude or (ignore_cache and ("__pycache__" in relative.parts or path.suffix == ".pyc")):
            continue
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise InstallError(f"Expected a regular skill file or directory at {path}")
        if path.is_file():
            yield relative, path


def tree_digest(directory, ignore_cache=False):
    return json_digest({relative.as_posix(): digest(path)
                        for relative, path in tree_files(directory, ignore_cache)})


def personal_skill_links(directory):
    if directory.resolve() != directory or not directory.is_dir():
        return
    for parent, children, files in os.walk(directory, followlinks=False):
        if "SKILL.md" in files:
            children.clear()
            continue
        children[:] = sorted(name for name in children if not name.startswith("."))
        for name in children:
            path = Path(parent) / name
            if path.is_symlink():
                yield path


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


def bundle_inventory(root, bundle, license_path, license_target):
    files = {license_target.relative_to(root).as_posix(): file_identity(license_path)}
    for name, (source, target, _) in bundle.items():
        for relative, path in tree_files(source, ignore_cache=name == SKILL_NAME):
            files[(target / relative).relative_to(root).as_posix()] = file_identity(path)
    return files


def stage_bundle(source, staging, scope, *, editable=False):
    revision = source_revision(source)
    if editable and revision is None:
        raise InstallError(f"An editable installation requires a Software OS Git checkout at {source}")
    bundle, license_path, lock = load_bundle(source, staging)
    license_target = staging / "software-os-upstream" / "LICENSE"
    files = bundle_inventory(staging, bundle, license_path, license_target)
    installed = {}
    for name, (path, target, expected) in bundle.items():
        ignore_cache = name == SKILL_NAME
        if editable and name == SKILL_NAME:
            target.symlink_to(path, target_is_directory=True)
        else:
            ignore = shutil.ignore_patterns("__pycache__", "*.pyc") if ignore_cache else None
            shutil.copytree(path, target, symlinks=True, ignore=ignore)
        if tree_digest(target, ignore_cache) != expected:
            raise InstallError(f"Skill {name!r} changed while preparing the installation")
        installed[name] = (target, target, expected)
    shutil.copy2(license_path, license_target, follow_symlinks=False)
    if (license_target.is_symlink() or digest(license_target) != lock["license"]["sha256"]
            or bundle_inventory(staging, installed, license_target, license_target) != files
            or source_revision(source) != revision):
        raise InstallError("The Software OS source changed while preparing the installation")

    record = {
        "schema_version": 1,
        "scope": scope,
        "mode": "editable" if editable else "stable",
        "revision": revision,
        "lock": lock,
        "paths": {name: target.relative_to(staging).as_posix()
                  for name, (_, target, _) in bundle.items()},
        "license": license_target.relative_to(staging).as_posix(),
        "owned_files": files,
    }
    if editable:
        record["source"] = str(source)
        record["owned_links"] = {SKILL_NAME: str(source / SKILL_PATH)}
        record["owned_files"] = {
            path: identity for path, identity in files.items() if not path.startswith(f"{SKILL_NAME}/")
        }
    return record, files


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
            for relative, path in tree_files(directory, ignore_cache=True, exclude=exclude)}


def installed_file_inventory(installation):
    return file_inventory(installation.root, exclude=(RECORD_NAME, *installation.record.get("owned_links", {})))


def stage_installation(source, staging, scope, *, editable=False):
    release = staging / "release"
    release.mkdir()
    record, files = stage_bundle(source, release, scope, editable=editable)
    launcher_files = stage_launcher(source, release)
    record["owned_files"].update(launcher_files)
    files.update(launcher_files)
    record["content_sha256"] = json_digest({
        "lock": record["lock"], "files": files,
    })
    (release / RECORD_NAME).write_text(record_text(record), encoding="utf-8")
    return read_generation(release, scope)


def launcher_link(root):
    return Path(os.path.relpath(root / CURRENT_NAME / "launcher", launcher_directory(root).parent))


def ensure_launcher(root):
    target = launcher_directory(root)
    ensure_directory(target.parent)
    destination = launcher_link(root)
    if target.is_symlink() and Path(os.readlink(target)) == destination:
        return False
    if target.exists() or target.is_symlink():
        raise InstallError(f"Managed launcher path is occupied at {target}")
    target.symlink_to(destination, target_is_directory=True)
    return True


def install_bundle(source, root, scope, *, editable=False, upgrade=False):
    current = read_installation(root, scope, check_bundle=not upgrade)
    if upgrade and current is None:
        raise InstallError(f"The {scope} installation is absent. Run install --{scope} first.")
    if upgrade and current.record["mode"] == "editable":
        return current, current
    ensure_directory(root)
    ensure_directory(root / RELEASES_NAME)
    with installation_transaction(root, scope) as transaction:
        candidate = stage_installation(source, transaction, scope, editable=editable)
        expected = candidate.record
        if current is not None:
            follows_source = editable and current.record.get("source") == expected["source"]
            same_bundle = current.record == expected or (
                follows_source and current.record["lock"] == expected["lock"]
                and current.record["owned_files"] == expected["owned_files"]
            )
            if not upgrade and current.record["mode"] != expected["mode"]:
                raise InstallError(f"Uninstall the {scope} installation before changing its mode.")
            if not upgrade and current.record != expected and not follows_source:
                if editable:
                    raise InstallError("Uninstall the editable installation before choosing another checkout.")
                raise InstallError(f"A different Software OS version is installed at {root}. Use upgrade.")
            if not upgrade or same_bundle:
                try:
                    verified = installed_file_inventory(current) == current.record["owned_files"]
                except InstallError:
                    if not upgrade:
                        raise
                    verified = False
                if not upgrade and not verified:
                    raise InstallError(f"Installed Software OS files differ at {current.root}")
                if same_bundle and verified:
                    ensure_launcher(root)
                    return current, current

        launcher_created = ensure_launcher(root)
        try:
            return current, activate_installation(root, transaction, candidate)
        finally:
            if launcher_created and current is None and not (root / CURRENT_NAME).is_symlink():
                launcher_directory(root).unlink()


@dataclass(frozen=True)
class LegacyEntry:
    path: Path
    scope: str
    archive_root: Path
    signature: tuple


@dataclass
class LegacyMigration:
    scope: str
    editable: bool
    root: Optional[Path]
    source: Path
    entries: list = field(default_factory=list)
    preserved: dict = field(default_factory=dict)

    @property
    def requires_global_lock(self):
        return any(entry.scope == "global" for entry in self.entries)

    def retire(self, path, scope, archive_root):
        if any(entry.path == path for entry in self.entries):
            return
        signature = legacy_signature(path)
        if signature is None:
            self.preserved[path] = "could not verify legacy contents"
        else:
            self.entries.append(LegacyEntry(path, scope, archive_root, signature))


def legacy_signature(path):
    if path.parent.resolve() != path.parent:
        return None
    try:
        if path.is_symlink():
            return "link", os.readlink(path)
        if path.is_file():
            return "file", file_identity(path)
        if path.is_dir():
            return "directory", file_inventory(path)
    except (InstallError, InstallationError, OSError):
        return None
    return None


def development_target(link, relative):
    if not link.is_symlink() or link.parent.resolve() != link.parent:
        return None
    try:
        target = link.resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if target.parts[-len(relative.parts):] != relative.parts:
        return None
    checkout = target.parents[len(relative.parts) - 1]
    if (checkout / LOCK_PATH).is_file() and (target / "SKILL.md").is_file():
        return checkout
    return None


def matching_project_skill(path, source):
    if path.is_symlink():
        return development_target(path, SKILL_PATH) is not None
    if path.resolve() != path or not path.is_dir():
        return False
    try:
        if file_inventory(path) == file_inventory(source / SKILL_PATH):
            return True
        revision = source_revision(source)
        if revision is None:
            return False
        # An unchanged copy can come from a previous checkout revision. Match
        # its complete file set and modes against the checkout's Git history.
        algorithm = "sha256" if len(revision) == 64 else "sha1"
        files = {}
        for relative, file in tree_files(path, ignore_cache=True):
            contents = file.read_bytes()
            blob = new_hash(algorithm, f"blob {len(contents)}\0".encode() + contents).hexdigest()
            mode = "100755" if file.stat().st_mode & 0o111 else "100644"
            files[relative.as_posix()] = mode, blob
        git = ["git", "-C", str(source)]
        environment = git_environment()
        history = subprocess.run(
            [*git, "log", "--all", "--format=%T", "--", str(SKILL_PATH)], env=environment,
            capture_output=True, text=True, check=True,
        )
        for tree in dict.fromkeys(history.stdout.splitlines()):
            listing = subprocess.run(
                [*git, "ls-tree", "-r", "-z", tree, "--", str(SKILL_PATH)], env=environment,
                capture_output=True, check=True,
            )
            expected = {}
            for entry in filter(None, listing.stdout.split(b"\0")):
                metadata, filename = entry.split(b"\t", 1)
                mode, _, blob = metadata.decode().split()
                expected[Path(os.fsdecode(filename)).relative_to(SKILL_PATH).as_posix()] = mode, blob
            if expected == files:
                return True
    except (InstallError, InstallationError, OSError, subprocess.CalledProcessError):
        pass
    return False


def matching_project_upstream(path, pin):
    if path.is_symlink():
        relative = pin.get("path")
        if not relative_path(relative) or development_target(path, VENDOR_PATH / relative) is None:
            return False
    elif path.resolve() != path or not path.is_dir():
        return False
    try:
        return tree_digest(path) == pin["sha256"]
    except (InstallError, InstallationError, OSError):
        return False


def plan_project_migration(plan, root, source):
    try:
        legacy = legacy_installation(root)
    except (InstallationError, OSError, RuntimeError):
        # An unrelated occupant of the legacy path conveys no ownership.
        return
    if legacy is None:
        return

    skills = legacy.root
    resolution = skills / LEGACY_RESOLUTION
    upstream = resolution.parent
    record = legacy.record
    archive_root = skills.parent / "software-os-legacy"
    entry = skills / SKILL_NAME
    if entry.exists() or entry.is_symlink():
        if matching_project_skill(entry, source):
            plan.retire(entry, "project", archive_root)
        else:
            plan.preserved[entry] = "modified or independently installed Software OS skill"

    for name, path in legacy.upstream_paths.items():
        if path != upstream / name:
            plan.preserved[path] = "reused or external upstream skill"
        elif matching_project_upstream(path, record["lock"]["skills"][name]):
            plan.retire(path, "project", archive_root)
        elif path.exists() or path.is_symlink():
            plan.preserved[path] = "modified or independently installed upstream skill"

    license_path = upstream / "LICENSE"
    if license_path.resolve() == license_path and license_path.is_file():
        if digest(license_path) == record["lock"]["license"]["sha256"]:
            plan.retire(license_path, "project", archive_root)
        else:
            plan.preserved[license_path] = "modified legacy license"
    plan.retire(resolution, "project", archive_root)


def personal_skill_roots():
    home = Path.home().resolve()
    codex_home = Path(os.environ.get("CODEX_HOME") or home / ".codex").expanduser().resolve()
    return tuple(dict.fromkeys((home / ".agents" / "skills", codex_home / "skills")))


def plan_legacy_migration(source, directory, scope, *, editable=False):
    root = project_root(directory) if scope == "project" else Path.home().resolve()
    plan = LegacyMigration(scope, editable, root, source)
    if scope == "project" and root is not None:
        plan_project_migration(plan, root, source)
    for personal in personal_skill_roots():
        for path in personal_skill_links(personal):
            checkout = development_target(path, SKILL_PATH)
            if checkout is None or skill_name(path) != SKILL_NAME:
                continue
            if path in plan.preserved:
                continue
            if scope == "global" or (editable and checkout == source):
                plan.retire(path, "global", personal.parent / "software-os-legacy")
            else:
                plan.preserved[path] = "personal development link outside the requested migration"
    return plan


def confirm_legacy_migration(plan, requested):
    if not plan.entries:
        for path, reason in plan.preserved.items():
            print(f"Keeping {path} ({reason}). Run install --global to migrate personal development links.")
        return True
    mode = "editable" if plan.editable else "stable"
    print(f"Legacy Codex installation found. This command will install {plan.scope} {mode} Software OS at {plan.root}.")
    print(f"  Source checkout {plan.source}")
    for entry in plan.entries:
        suffix = f" (link target {entry.signature[1]})" if entry.signature[0] == "link" else ""
        print(f"  Archive {entry.scope} legacy path {entry.path}{suffix} under {entry.archive_root}")
    for path, reason in plan.preserved.items():
        print(f"  Keep {path} ({reason})")
    if plan.scope == "project" and plan.requires_global_lock:
        print("  Retiring the personal development link removes its user-wide entry from Codex.")
        print("  This editable installation serves the selected worktree.")
    if plan.preserved:
        print("  Retained legacy skills may still appear in the Codex skill list.")
    if requested is None:
        try:
            requested = input("Migrate these legacy paths? [y/N] ").strip().casefold() in {"y", "yes"}
        except EOFError:
            requested = False
            print()
    if not requested:
        print("Migration declined. No installation changes made.")
    return requested


def archive_legacy_migration(plan):
    destinations = {}
    for entry in plan.entries:
        if legacy_signature(entry.path) != entry.signature:
            print(f"Kept legacy path {entry.path} because it changed during migration.")
            continue
        if entry.archive_root not in destinations:
            ensure_directory(entry.archive_root)
            destinations[entry.archive_root] = Path(tempfile.mkdtemp(prefix="migration-", dir=entry.archive_root))
        destination = destinations[entry.archive_root] / entry.path.relative_to(entry.archive_root.parent / "skills")
        destination.parent.mkdir(parents=True, exist_ok=True)
        entry.path.rename(destination)
        print(f"Archived {entry.path} to {destination}")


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
    upgrade_command = commands.add_parser("upgrade", help="upgrade the selected managed installation")
    uninstall_command = commands.add_parser("uninstall", help="remove the selected managed installation")
    for command in (install_command, status_command, upgrade_command, uninstall_command):
        scopes = command.add_mutually_exclusive_group(required=command is not status_command)
        scopes.add_argument("--global", dest="scope", action="store_const", const="global",
                            help="select the user-wide installation")
        scopes.add_argument("--project", dest="scope", action="store_const", const="project",
                            help="select the current Git worktree")
    install_command.add_argument("--editable", action="store_true", help="follow a development checkout")
    migration = install_command.add_mutually_exclusive_group()
    migration.add_argument("--migrate", action="store_true", default=None,
                           help="accept any legacy migration shown for this install")
    migration.add_argument("--no-migrate", dest="migrate", action="store_false",
                           help="decline legacy migration and leave affected installs in place")
    enrollment_choice = uninstall_command.add_mutually_exclusive_group()
    enrollment_choice.add_argument("--remove-enrollment", action="store_true", default=None,
                                   help="remove managed AGENTS.md instructions when no fallback is available")
    enrollment_choice.add_argument("--keep-enrollment", dest="remove_enrollment", action="store_false",
                                   help="keep managed AGENTS.md instructions")
    status_command.add_argument("--json", action="store_true", help="emit machine-readable status")
    args = parser.parse_args(argv)
    if args.command == "install" and args.editable and args.scope == "global":
        install_command.error("--editable requires --project")
    if args.command == "uninstall" and args.scope == "global" and args.remove_enrollment is not None:
        uninstall_command.error("Enrollment options require --project")
    return args


def describe_installation(installation):
    if installation is None:
        return None
    record = installation.record
    revision, content_sha256 = installation_version(installation)
    description = {
        "scope": record["scope"],
        "mode": record["mode"],
        "path": str(installation.root),
        "revision": revision,
        "content_sha256": content_sha256,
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
    legacy = {}
    for selected in (scope,) if scope else ("project", "global"):
        plan = plan_legacy_migration(SOURCE, directory, selected)
        if plan.entries:
            legacy[selected] = [str(entry.path) for entry in plan.entries]
    if json_output:
        result = {"effective": effective, "global_fallback": global_fallback}
        if legacy:
            result["legacy"] = legacy
        print(json.dumps(result, indent=2))
    else:
        label = f"{scope.capitalize()} installation" if scope else "Effective installation"
        print_installation(label, effective)
        if effective is not None and effective["scope"] == "project" and scope is None:
            print_installation("Global fallback", global_fallback)
        for selected, paths in legacy.items():
            print(f"Legacy {selected} installation detected. Run install --{selected} to review migration.")
            for path in paths:
                print(f"  {path}")


def installed_enrollment_template(root, scope):
    try:
        installation = read_installation(root, scope, check_bundle=False)
        if installation is None:
            return None
        path = installation.skill_dir / "assets/enrollment.md"
        record = installation.record
        if record["mode"] == "editable":
            expected = Path(record["source"]) / SKILL_PATH / "assets/enrollment.md"
            if path.resolve() != expected:
                return None
        else:
            owned = record["owned_files"].get(path.relative_to(installation.root).as_posix())
            if owned is None or path.resolve() != path or file_identity(path) != owned:
                return None
        return enrollment.read_template(path)
    except (InstallationError, enrollment.Conflict, OSError, RuntimeError):
        return None


def cleanup_enrollment(path, requested, template):
    if requested is False:
        return
    try:
        if enrollment.file_state(path) is None:
            return
        original = path.read_bytes()
        try:
            updated, _ = enrollment.plan("remove", original, template=template)
        except enrollment.Conflict:
            if template is None:
                raise
            template = None
            updated, _ = enrollment.plan("remove", original)
        if updated == original:
            return
        if requested is None:
            try:
                reply = input(f"Remove the managed Software OS section from {path}? [y/N] ")
            except EOFError:
                reply = ""
                print()
            if reply.strip().casefold() not in {"y", "yes"}:
                print("Kept enrollment. Run uninstall --project --remove-enrollment to remove it.")
                return
        print(f"{path}: {enrollment.update(path, 'remove', template=template)}")
    except (enrollment.Conflict, OSError) as error:
        print(f"Kept enrollment at {path}. {error}", file=sys.stderr)


def mutate_installation(args, directory, root):
    scope = args.scope
    migration = None
    if args.command == "install":
        migration = plan_legacy_migration(SOURCE, directory, scope, editable=args.editable)
        if not confirm_legacy_migration(migration, args.migrate):
            return

    for path in recover_transactions(root, scope):
        print(f"Preserved files at {path}.")

    if args.command == "uninstall":
        template = None
        if scope == "project" and args.remove_enrollment is not False:
            template = installed_enrollment_template(root, scope)
        removed, preserved = remove_installation(root, scope, launcher_directory(root), launcher_link(root))
        print(f"Removed the {scope} installation." if removed else f"{scope.capitalize()} installation is already absent.")
        for path in preserved:
            print(f"Preserved files at {path}.")
        effective = effective_installation(directory)
        print_installation("Effective installation", describe_installation(effective))
        if scope == "project" and effective is None:
            cleanup_enrollment(root.parents[1] / "AGENTS.md", args.remove_enrollment, template)
        return

    if args.command == "upgrade":
        previous, current = install_bundle(SOURCE, root, scope, upgrade=True)
        if current.record["mode"] == "editable":
            print("The linked checkout controls this editable installation.")
        if previous is not current:
            print_installation("Previous installation", describe_installation(previous))
        label = "Existing installation" if previous is current else "New installation"
        print_installation(label, describe_installation(current))
        return

    previous, current = install_bundle(SOURCE, root, scope, editable=args.editable)
    archive_legacy_migration(migration)
    label = "Existing installation" if previous is current else "New installation"
    print_installation(label, describe_installation(current))


def main():
    args = parse_args(sys.argv[1:])
    directory = Path.cwd().resolve()
    try:
        if args.command == "status":
            status(directory, args.scope, args.json)
            return
        root = managed_root(args.scope, directory)
        if root is None:
            raise InstallError("Run the installer from inside the target Git worktree")
        roots = [root]
        if args.command == "install" and args.editable:
            roots.append(managed_root("global", directory))
        with lock_scopes(*roots):
            mutate_installation(args, directory, root)
    except (InstallError, InstallationError, OSError, RuntimeError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
