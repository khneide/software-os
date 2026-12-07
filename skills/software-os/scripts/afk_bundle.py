"""Capture and verify the procedure and upstream skills approved for an AFK run."""

import hashlib
import json
import os
from pathlib import Path

from afk import PreflightError, __file__ as AFK_SCRIPT, unique_fields
from installation import (
    InstallationError, active_skill_directory, installation_for_skill, legacy_installation,
    read_pinned_upstream, scan_files,
)


SKILL_LOCATION = Path(AFK_SCRIPT).absolute().parents[1]
SKILL_ROOT = SKILL_LOCATION.resolve()
RETAINED_ENTRY = Path("software-os/scripts/afk.py")
REQUIRED_FILES = {
    "software-os/scripts/afk.py",
    "software-os/scripts/afk_bundle.py",
    "software-os/scripts/afk_coordinator.py",
    "software-os/scripts/afk_handback.py",
    "software-os/scripts/afk_recovery.py",
    "software-os/scripts/afk_worker.py",
    "upstream/tdd/SKILL.md",
}


def scan(root, *, ignore_cache=False):
    try:
        return scan_files(root, ignore_cache=ignore_cache)
    except InstallationError as error:
        raise PreflightError(str(error)) from error


def read_json(path):
    if path.resolve() != path or not path.is_file():
        raise PreflightError(f"Expected a bundle record at {path}.")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)


def upstream_source(checkout):
    try:
        installation = installation_for_skill(SKILL_LOCATION) or legacy_installation(checkout)
    except InstallationError as error:
        raise PreflightError(str(error)) from error
    if installation is not None:
        return installation.record["lock"], installation.upstream_paths, installation.license_path

    # When running straight from a Software OS development checkout, use its vendor tree.
    source = SKILL_ROOT.parents[1] / "vendor"
    lock = source / "mattpocock-skills.lock.json"
    if SKILL_ROOT.parent.name == "skills" and lock.is_file():
        manifest = read_json(lock)
        vendor = source / "mattpocock-skills"
        return (manifest, {name: vendor / skill["path"] for name, skill in manifest["skills"].items()},
                vendor / "LICENSE")
    raise PreflightError(f"Missing pinned upstream resolution for {checkout}. Rerun the Software OS installer.")


def resume_entry_path():
    return active_skill_directory(SKILL_LOCATION) / "scripts" / "afk.py"


def digests(files):
    return {name: hashlib.sha256(data).hexdigest() for name, (data, _) in files.items()}


def upstream_files(checkout):
    lock, paths, license_path = upstream_source(checkout)
    if "tdd" not in paths:
        raise PreflightError("The upstream resolution lacks the required TDD skill.")
    try:
        files = read_pinned_upstream(lock, paths, license_path)
    except InstallationError as error:
        raise PreflightError(str(error)) from error
    return lock["revision"], files


def capture(checkout):
    revision, upstream = upstream_files(checkout)
    software_os = scan(SKILL_ROOT, ignore_cache=True)
    files = {f"software-os/{relative}": value for relative, value in software_os.items()}
    files.update({f"upstream/{relative}": value for relative, value in upstream.items()})
    return {"upstream_revision": revision, "files": describe(files)}, files


def describe(files):
    content = digests(files)
    return {name: {"sha256": content[name], "executable": executable} for name, (_, executable) in files.items()}


def retain(staging_root, files):
    """Write a complete snapshot inside the private run staging directory."""
    directory = staging_root / "execution"
    directory.mkdir(mode=0o700)
    for relative, (contents, executable) in files.items():
        destination = directory / relative
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with destination.open("xb") as output:
            output.write(contents)
            output.flush()
            os.fchmod(output.fileno(), 0o500 if executable else 0o400)
            os.fsync(output.fileno())


def verify(definition, *, staging_root=None):
    root = Path(definition["run_dir"]) if staging_root is None else staging_root
    directory = root / "execution"
    try:
        actual = describe(scan(directory))
    except (OSError, PreflightError) as error:
        raise PreflightError(f"Cannot read the approved execution bundle at {directory}: {error}") from error
    expected = definition.get("execution", {}).get("files")
    if actual != expected or not REQUIRED_FILES <= actual.keys():
        raise PreflightError(f"The approved execution bundle changed at {directory}. Restore its exact files.")
    return directory / RETAINED_ENTRY


def require_running_release(definition):
    """Direct API calls must run the same code as the approved snapshot."""
    files = scan(SKILL_ROOT, ignore_cache=True)
    expected = definition["execution"]["files"]
    software_os = {name.removeprefix("software-os/"): value for name, value in expected.items()
                   if name.startswith("software-os/")}
    if software_os != describe(files):
        raise PreflightError("Run resume from the installed afk.py entry point to select the approved release.")
