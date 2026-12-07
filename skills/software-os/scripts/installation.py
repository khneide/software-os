"""Resolve the managed Software OS bundle from a Codex launch directory."""

import argparse
from dataclasses import dataclass
import errno
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess


MANAGED_PATH = Path(".agents/software-os")
CURRENT_NAME = "current"
RELEASES_NAME = "releases"
RECORD_NAME = "installation.json"
SKILL_NAME = "software-os"
SOURCE_SKILL_PATH = Path("skills") / SKILL_NAME
LEGACY_RESOLUTION = Path("software-os-upstream/software-os-resolution.json")


class InstallationError(Exception):
    """An installed bundle is unavailable or has invalid metadata."""


def git_environment():
    return {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}


def project_root(directory):
    directory = Path(directory).resolve()
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], cwd=directory, env=git_environment(),
            capture_output=True,
        )
    except FileNotFoundError:
        return None
    if result.returncode:
        return None
    root = Path(os.fsdecode(result.stdout.removesuffix(b"\n"))).resolve()
    if not directory.is_relative_to(root):
        raise InstallationError(f"Launch directory is outside the Git worktree at {root}.")
    return root


def source_revision(source):
    # An exported source bundle has no Git metadata of its own.
    if not (source / ".git").exists():
        return None
    result = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD^{commit}"], cwd=source,
        capture_output=True, text=True, check=False, env=git_environment(),
    )
    revision = result.stdout.strip()
    if result.returncode or not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", revision):
        raise InstallationError(f"Cannot determine the Software OS Git revision at {source}.")
    return revision


def managed_root(scope, directory):
    if scope == "global":
        return Path.home().resolve() / MANAGED_PATH
    if scope == "project":
        root = project_root(directory)
        return root / MANAGED_PATH if root else None
    raise InstallationError(f"Unknown Software OS installation scope {scope!r}.")


@dataclass(frozen=True)
class Installation:
    root: Path
    record: dict

    @property
    def skill_dir(self):
        return self.root / self.record["paths"][SKILL_NAME]

    @property
    def current_skill_dir(self):
        return active_skill_directory(self.skill_dir)

    @property
    def upstream_paths(self):
        return {name: self.root / self.record["paths"][name] for name in self.record["lock"]["skills"]}

    @property
    def license_path(self):
        return self.root / self.record["license"]


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InstallationError(f"Duplicate installation field {key!r}.")
        result[key] = value
    return result


def relative_path(value):
    if not isinstance(value, str) or not value or "\0" in value:
        return False
    path = Path(value)
    return bool(path.parts) and not path.is_absolute() and ".." not in path.parts


def valid_lock(lock):
    if not isinstance(lock, dict) or not isinstance(lock.get("revision"), str):
        return False
    license = lock.get("license")
    skills = lock.get("skills")
    return (bool(re.fullmatch(r"[0-9a-f]{40}", lock["revision"]))
            and isinstance(license, dict) and is_checksum(license.get("sha256"))
            and isinstance(skills, dict) and bool(skills) and all(
                name != SKILL_NAME and re.fullmatch(r"[a-z0-9-]+", name) and isinstance(info, dict)
                and is_checksum(info.get("sha256")) for name, info in skills.items()
            ))


def is_checksum(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{64}", value))


def read_record(path):
    if path.resolve() != path or not path.is_file():
        raise InstallationError(f"Missing installation record at {path}.")
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    except (ValueError, InstallationError) as error:
        raise InstallationError(f"Invalid installation record at {path}: {error}") from error


def read_generation(root, scope=None, *, check_bundle=True):
    record_path = root / RECORD_NAME
    record = read_record(record_path)
    if (not isinstance(record, dict) or type(record.get("schema_version")) is not int
            or record["schema_version"] != 1 or record.get("scope") not in ("project", "global")
            or (scope is not None and record["scope"] != scope)
            or record.get("mode") not in ("stable", "editable")
            or (record["scope"] == "global" and record["mode"] != "stable")
            or not is_checksum(record.get("content_sha256")) or not valid_lock(record.get("lock"))):
        raise InstallationError(f"Invalid installation record at {record_path}.")
    revision = record.get("revision")
    paths = record.get("paths")
    if ("revision" not in record or (revision is not None and (
            not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", revision)))
            or not isinstance(paths, dict) or paths.keys() != {SKILL_NAME, *record["lock"]["skills"]}
            or not all(relative_path(path) for path in (*paths.values(), record.get("license")))
            or not isinstance(record.get("owned_files"), dict)):
        raise InstallationError(f"Invalid paths or version in installation record at {record_path}.")
    editable = record["mode"] == "editable"
    source = record.get("source")
    links = record.get("owned_links")
    if editable:
        if (not isinstance(source, str) or "\0" in source or not Path(source).is_absolute()
                or ".." in Path(source).parts or revision is None or paths[SKILL_NAME] != SKILL_NAME
                or links != {SKILL_NAME: str(Path(source) / SOURCE_SKILL_PATH)}):
            raise InstallationError(f"Invalid editable source or link in installation record at {record_path}.")
    elif source is not None or links:
        raise InstallationError(f"Unexpected editable source or link in installation record at {record_path}.")
    installation = Installation(root, record)
    if not check_bundle:
        return installation
    entry = installation.skill_dir / "SKILL.md"
    if editable:
        target = Path(links[SKILL_NAME])
        if (not installation.skill_dir.is_symlink() or Path(os.readlink(installation.skill_dir)) != target
                or entry.resolve() != target / "SKILL.md" or not entry.is_file()):
            raise InstallationError(f"Missing or invalid editable skill at {installation.skill_dir} from {source}.")
    entries = [installation.license_path, *(path / "SKILL.md" for path in installation.upstream_paths.values())]
    if not editable:
        entries.append(entry)
    for path in entries:
        if not path.is_file() or path.resolve() != path:
            raise InstallationError(f"Missing or invalid installed bundle file at {path}.")
    return installation


def read_installation(root, scope, *, check_bundle=True):
    if root is None:
        return None
    pointer = root / CURRENT_NAME
    try:
        target = Path(os.readlink(pointer))
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as error:
        if error.errno == errno.EINVAL:
            raise InstallationError(f"Invalid installation pointer at {pointer}.") from error
        raise
    generation = root / target
    if target.parent != Path(RELEASES_NAME) or generation.resolve() != generation:
        raise InstallationError(f"Invalid installation pointer at {pointer}.")
    return read_generation(generation, scope, check_bundle=check_bundle)


def effective_installation(directory):
    project = read_installation(managed_root("project", directory), "project")
    return project or read_installation(managed_root("global", directory), "global")


def legacy_installation(checkout):
    """Read the recorded pins used by the previous project-only installer."""
    root = Path(checkout) / ".agents/skills"
    resolution = root / LEGACY_RESOLUTION
    if not resolution.exists() and not resolution.is_symlink():
        return None
    record = read_record(resolution)
    if (not isinstance(record, dict) or record.keys() != {"schema_version", "lock", "paths"}
            or type(record["schema_version"]) is not int or record["schema_version"] != 1 or not valid_lock(record["lock"])
            or not isinstance(record["paths"], dict) or record["paths"].keys() != record["lock"]["skills"].keys()
            or not all(isinstance(path, str) and "\0" not in path and Path(path).is_absolute()
                       for path in record["paths"].values())):
        raise InstallationError(f"Invalid legacy installation record at {resolution}.")
    return Installation(root, {
        **record, "scope": "project", "paths": {SKILL_NAME: SKILL_NAME, **record["paths"]},
        "license": str(LEGACY_RESOLUTION.with_name("LICENSE")),
    })


def generation_for_skill(skill_dir):
    # Resolve the active pointer without dereferencing an editable skill directory.
    generation = skill_dir.parent.resolve()
    if (generation.parent.name == RELEASES_NAME
            and generation.parent.parent.parts[-len(MANAGED_PATH.parts):] == MANAGED_PATH.parts):
        return generation
    return None


def installation_for_skill(skill_dir):
    generation = generation_for_skill(skill_dir)
    if generation is None:
        return None
    installation = read_generation(generation)
    if installation.skill_dir != generation / skill_dir.name:
        raise InstallationError(f"The installation record does not match the skill at {skill_dir}.")
    return installation


def active_skill_directory(skill_dir):
    """Give recovery commands a path that stays valid across upgrades."""
    generation = generation_for_skill(skill_dir)
    if generation is None:
        return skill_dir
    return generation.parents[1] / CURRENT_NAME / skill_dir.name


def scan_files(root, *, ignore_cache=False):
    """Read ordinary bundle files without following links within the tree."""
    if not root.is_dir() or root.resolve() != root:
        raise InstallationError(f"Expected a canonical bundle directory at {root}.")
    files = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if ignore_cache and ("__pycache__" in relative.parts or path.suffix == ".pyc"):
            continue
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise InstallationError(f"Expected an ordinary bundle file or directory at {path}.")
        if path.is_file():
            files[relative.as_posix()] = path.read_bytes(), bool(path.stat().st_mode & 0o111)
    return files


def json_digest(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def installation_version(installation):
    record = installation.record
    if record["mode"] != "editable":
        return record["revision"], record["content_sha256"]
    source = Path(record["source"])
    revision = source_revision(source)
    files = dict(record["owned_files"])
    for path, (contents, executable) in scan_files(source / SOURCE_SKILL_PATH, ignore_cache=True).items():
        files[f"{SKILL_NAME}/{path}"] = {"sha256": sha256(contents).hexdigest(), "executable": executable}
    return revision, json_digest({"lock": record["lock"], "files": files})


def read_pinned_upstream(lock, paths, license_path):
    if not valid_lock(lock) or paths.keys() != lock["skills"].keys():
        raise InstallationError("The upstream resolution is invalid. Rerun the Software OS installer.")
    license_bytes = license_path.read_bytes()
    if sha256(license_bytes).hexdigest() != lock["license"]["sha256"]:
        raise InstallationError(f"Pinned upstream license differs at {license_path}.")
    files = {"LICENSE": (license_bytes, False)}
    for name, info in lock["skills"].items():
        directory = paths[name].resolve()
        contents = scan_files(directory)
        checksums = {relative: sha256(data).hexdigest() for relative, (data, _) in contents.items()}
        digest = json_digest(checksums)
        if "SKILL.md" not in contents or digest != info["sha256"]:
            raise InstallationError(f"Pinned upstream skill {name!r} differs at {directory}.")
        files.update({f"{name}/{relative}": value for relative, value in contents.items()})
    files["lock.json"] = (json.dumps(lock, sort_keys=True, indent=2).encode() + b"\n", False)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path.cwd(), help="Codex launch directory")
    args = parser.parse_args()
    try:
        installation = effective_installation(args.directory)
        if installation is None:
            raise InstallationError("No managed Software OS installation is available here.")
        read_pinned_upstream(installation.record["lock"], installation.upstream_paths, installation.license_path)
        revision, content_sha256 = installation_version(installation)
    except (InstallationError, OSError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps({
        "entry": str(installation.skill_dir / "SKILL.md"),
        "skill_dir": str(installation.skill_dir),
        "upstream_paths": {name: str(path) for name, path in installation.upstream_paths.items()},
        "scope": installation.record["scope"],
        "mode": installation.record["mode"],
        "revision": revision,
        "content_sha256": content_sha256,
        "upstream_revision": installation.record["lock"]["revision"],
    }, sort_keys=True))


if __name__ == "__main__":
    main()
