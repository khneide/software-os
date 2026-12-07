"""Resolve the managed Software OS bundle from a Codex launch directory."""

import argparse
from dataclasses import dataclass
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


class InstallationError(Exception):
    """An installed bundle is unavailable or has invalid metadata."""


def project_root(directory):
    directory = Path(directory).resolve()
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], cwd=directory, env=environment,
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
        return self.root.parents[1] / CURRENT_NAME / self.record["paths"][SKILL_NAME]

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


def read_generation(root, scope=None):
    record_path = root / RECORD_NAME
    if record_path.is_symlink() or not record_path.is_file():
        raise InstallationError(f"Missing managed installation record at {record_path}.")
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    except (ValueError, InstallationError) as error:
        raise InstallationError(f"Invalid installation record at {record_path}: {error}") from error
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
    installation = Installation(root, record)
    entries = (
        installation.skill_dir / "SKILL.md", installation.license_path,
        *(path / "SKILL.md" for path in installation.upstream_paths.values()),
    )
    for path in entries:
        if not path.is_file() or (record["mode"] == "stable" and path.resolve() != path):
            raise InstallationError(f"Missing or invalid installed bundle file at {path}.")
    return installation


def read_installation(root, scope):
    if root is None:
        return None
    pointer = root / CURRENT_NAME
    if not pointer.is_symlink():
        if pointer.exists():
            raise InstallationError(f"Invalid installation pointer at {pointer}.")
        return None
    target = Path(os.readlink(pointer))
    generation = root / target
    if target.parent != Path(RELEASES_NAME) or generation.resolve() != generation:
        raise InstallationError(f"Invalid installation pointer at {pointer}.")
    return read_generation(generation, scope)


def effective_installation(directory):
    project = read_installation(managed_root("project", directory), "project")
    return project or read_installation(managed_root("global", directory), "global")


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path.cwd(), help="Codex launch directory")
    args = parser.parse_args()
    try:
        installation = effective_installation(args.directory)
        if installation is None:
            raise InstallationError("No managed Software OS installation is available here.")
    except (InstallationError, OSError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps({
        "entry": str(installation.skill_dir / "SKILL.md"),
        "skill_dir": str(installation.skill_dir),
        "upstream_paths": {name: str(path) for name, path in installation.upstream_paths.items()},
        "scope": installation.record["scope"],
        "mode": installation.record["mode"],
        "revision": installation.record["revision"],
        "content_sha256": installation.record["content_sha256"],
        "upstream_revision": installation.record["lock"]["revision"],
    }, sort_keys=True))


if __name__ == "__main__":
    main()
