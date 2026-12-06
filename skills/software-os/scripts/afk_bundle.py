"""Capture and verify the procedure and upstream skills approved for an AFK run."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import mkdtemp

from afk import PreflightError, unique_fields


SKILL_ROOT = Path(__file__).resolve().parents[1]
RETAINED_ENTRY = Path("software-os/scripts/afk.py")
RESOLUTION = "software-os-resolution.json"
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
    """Read a tree as ordinary files without following links within the tree."""
    if not root.is_dir() or root.resolve() != root:
        raise PreflightError(f"Expected a canonical bundle directory at {root}.")
    files = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if ignore_cache and ("__pycache__" in relative.parts or path.suffix == ".pyc"):
            continue
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise PreflightError(f"Expected an ordinary bundle file or directory at {path}.")
        if path.is_file():
            files[relative.as_posix()] = path.read_bytes(), bool(path.stat().st_mode & 0o111)
    return files


def read_json(path):
    if path.resolve() != path or not path.is_file():
        raise PreflightError(f"Expected a bundle record at {path}.")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)


def upstream_source(checkout):
    installed = Path(checkout) / ".agents/skills/software-os-upstream"
    resolution = installed / RESOLUTION
    if resolution.exists() or resolution.is_symlink():
        record = read_json(resolution)
        if (not isinstance(record, dict) or record.keys() != {"schema_version", "lock", "paths"}
                or record["schema_version"] != 1):
            raise PreflightError(f"Invalid installed upstream resolution at {resolution}.")
        return record["lock"], record["paths"], installed / "LICENSE"

    # When running straight from a Software OS development checkout, use its vendor tree.
    source = SKILL_ROOT.parents[1] / "vendor"
    lock = source / "mattpocock-skills.lock.json"
    if SKILL_ROOT.parent.name == "skills" and lock.is_file():
        manifest = read_json(lock)
        vendor = source / "mattpocock-skills"
        return (manifest, {name: str(vendor / skill["path"]) for name, skill in manifest["skills"].items()},
                vendor / "LICENSE")
    raise PreflightError(f"Missing pinned upstream resolution at {resolution}. Rerun the Software OS installer.")


def digests(files):
    return {name: hashlib.sha256(data).hexdigest() for name, (data, _) in files.items()}


def upstream_files(checkout):
    lock, paths, license_path = upstream_source(checkout)
    if (not isinstance(lock, dict) or not isinstance(lock.get("revision"), str)
            or not re.fullmatch(r"[a-f0-9]{40}", lock["revision"]) or not isinstance(lock.get("skills"), dict)
            or "tdd" not in lock["skills"] or not isinstance(paths, dict) or paths.keys() != lock["skills"].keys()):
        raise PreflightError("The installed upstream resolution is invalid. Rerun the Software OS installer.")
    license_bytes = license_path.read_bytes()
    if hashlib.sha256(license_bytes).hexdigest() != lock.get("license", {}).get("sha256"):
        raise PreflightError(f"Pinned upstream license differs at {license_path}.")
    files = {"LICENSE": (license_bytes, False)}
    for name, info in lock["skills"].items():
        if (not re.fullmatch(r"[a-z0-9-]+", name) or not isinstance(info, dict)
                or not isinstance(paths[name], str) or not Path(paths[name]).is_absolute()):
            raise PreflightError("Invalid upstream skill in the installed resolution.")
        directory = Path(paths[name]).resolve()
        contents = scan(directory)
        digest = hashlib.sha256(json.dumps(digests(contents), sort_keys=True).encode()).hexdigest()
        if "SKILL.md" not in contents or digest != info.get("sha256"):
            raise PreflightError(f"Pinned upstream skill {name!r} differs at {directory}.")
        files.update({f"{name}/{relative}": value for relative, value in contents.items()})
    files["lock.json"] = (json.dumps(lock, sort_keys=True, indent=2).encode() + b"\n", False)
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


def retain(directory, files):
    """Publish a complete snapshot before the run starts dispatching."""
    temporary = Path(mkdtemp(prefix=".execution-", dir=directory.parent))
    try:
        for relative, (contents, executable) in files.items():
            destination = temporary / relative
            destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with destination.open("xb") as output:
                output.write(contents)
                output.flush()
                # A stopped coordinator must leave the bytes available to the next process.
                os.fsync(output.fileno())
            destination.chmod(0o500 if executable else 0o400)
        temporary.rename(directory)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)


def verify(definition):
    directory = Path(definition["run_dir"]) / "execution"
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
