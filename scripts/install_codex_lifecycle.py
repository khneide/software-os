"""Serialize and recover mutations of managed Codex installations."""

from contextlib import ExitStack, contextmanager
import errno
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import stat
from uuid import uuid4

from installation import (
    CURRENT_NAME, RELEASES_NAME, RECORD_NAME, Installation, InstallationError,
    is_checksum, read_generation, relative_path,
)


GENERATION_NAME = re.compile(r"[0-9a-f]{32}\Z")
TRANSACTION_PREFIX = ".install-"
TRANSACTION_MARKER = "software-os-installation"


@contextmanager
def lock_scopes(*roots):
    # Home and worktree directory inodes outlive their installations. Keeping
    # the descriptors open avoids a stale lock after an interrupted process.
    directories = {root.parents[1].resolve() for root in roots}
    with ExitStack() as stack:
        for directory in sorted(directories):
            descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            stack.callback(os.close, descriptor)
            fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield


def file_identity(path):
    return {"sha256": sha256(path.read_bytes()).hexdigest(),
            "executable": bool(path.stat().st_mode & 0o111)}


def record_text(record):
    return json.dumps(record, indent=2, sort_keys=True) + "\n"


def owned_inventory(record):
    files = record["owned_files"]
    links = record.get("owned_links", {})
    if not isinstance(links, dict) or files.keys() & links.keys():
        raise InstallationError("Invalid managed installation ownership.")
    if not all(relative_path(path) and Path(path).as_posix() == path and path != RECORD_NAME
               for path in (*files, *links)):
        raise InstallationError("Invalid managed installation ownership path.")
    if not all(isinstance(info, dict) and info.keys() == {"sha256", "executable"}
               and is_checksum(info["sha256"]) and type(info["executable"]) is bool
               for info in files.values()):
        raise InstallationError("Invalid managed installation file identity.")
    if links and (record["mode"] != "editable" or links.keys() != {record["paths"]["software-os"]}
                  or not all(isinstance(value, str) and Path(value).is_absolute()
                             for value in links.values())):
        raise InstallationError("Invalid managed installation link identity.")
    return files, links


def remove_empty_directory(path):
    try:
        path.rmdir()
    except FileNotFoundError:
        pass
    except OSError as error:
        if error.errno not in (errno.ENOTEMPTY, errno.EEXIST, errno.ENOTDIR):
            raise


def direct_path(path):
    try:
        return path.resolve() == path
    except RuntimeError:
        return False


def retire_generation(generation, scope):
    """Remove matching owned entries, returning whether any files remain."""
    if not generation.exists() and not generation.is_symlink():
        return False
    if not direct_path(generation) or not generation.is_dir():
        return True
    record_path = generation / RECORD_NAME
    try:
        installation = read_generation(generation, scope, check_bundle=False)
        files, links = owned_inventory(installation.record)
    except InstallationError:
        return True

    directories = {generation}
    for relative, identity in files.items():
        path = generation / relative
        if not direct_path(path.parent):
            continue
        directories.update(generation / parent for parent in Path(relative).parents)
        try:
            mode = path.lstat().st_mode
        except (FileNotFoundError, NotADirectoryError):
            continue
        if stat.S_ISREG(mode) and file_identity(path) == identity:
            path.unlink()
    for relative, target in links.items():
        path = generation / relative
        if direct_path(path.parent) and path.is_symlink() and os.readlink(path) == target:
            path.unlink()
    for directory in sorted(directories - {generation}, key=lambda path: len(path.parts), reverse=True):
        remove_empty_directory(directory)
    if record_path.read_bytes() == record_text(installation.record).encode("utf-8"):
        record_path.unlink()
    remove_empty_directory(generation)
    return generation.exists()


def transaction_generation(root, transaction):
    return root / RELEASES_NAME / transaction.name.removeprefix(TRANSACTION_PREFIX)


def recover_transaction(root, transaction, scope):
    marker = transaction / TRANSACTION_MARKER
    if not direct_path(transaction) or not transaction.is_dir():
        return None
    if not marker.exists() and not marker.is_symlink():
        remove_empty_directory(transaction)
        return None
    if marker.is_symlink() or not marker.is_file() or marker.read_bytes() != transaction.name.encode("ascii"):
        return None
    generation = transaction_generation(root, transaction)
    pointer = root / CURRENT_NAME
    active = pointer.is_symlink() and Path(os.readlink(pointer)) == generation.relative_to(root)
    preserved = generation if not active and retire_generation(generation, scope) else None
    shutil.rmtree(transaction)
    return preserved


def recover_transactions(root, scope):
    if not direct_path(root):
        raise InstallationError(f"Installation directory is occupied at {root}.")
    preserved = []
    for transaction in sorted(root.glob(f"{TRANSACTION_PREFIX}*")):
        if GENERATION_NAME.fullmatch(transaction.name.removeprefix(TRANSACTION_PREFIX)):
            path = recover_transaction(root, transaction, scope)
            if path is not None:
                preserved.append(path)
    return preserved


@contextmanager
def installation_transaction(root, scope):
    transaction = root / f"{TRANSACTION_PREFIX}{uuid4().hex}"
    transaction.mkdir()
    (transaction / TRANSACTION_MARKER).write_text(transaction.name, encoding="utf-8")
    try:
        yield transaction
    finally:
        preserved = recover_transaction(root, transaction, scope)
        if preserved is not None:
            print(f"Preserved files at {preserved}.")


def activate_installation(root, transaction, candidate):
    generation = transaction_generation(root, transaction)
    pointer = transaction / CURRENT_NAME
    pointer.symlink_to(generation.relative_to(root), target_is_directory=True)
    candidate.root.rename(generation)
    pointer.replace(root / CURRENT_NAME)
    return Installation(generation, candidate.record)


def remove_installation(root, scope, launcher, expected_link):
    pointer = root / CURRENT_NAME
    releases = root / RELEASES_NAME
    if not direct_path(releases):
        raise InstallationError(f"Installation directory is occupied at {releases}.")
    installed = pointer.is_symlink()
    if installed:
        destination = Path(os.readlink(pointer))
        if destination.parent != Path(RELEASES_NAME) or not GENERATION_NAME.fullmatch(destination.name):
            raise InstallationError(f"Invalid installation pointer at {pointer}.")
        pointer.unlink()
    elif pointer.exists():
        raise InstallationError(f"Invalid installation pointer at {pointer}.")

    preserved = []
    if direct_path(launcher.parent) and launcher.is_symlink():
        if Path(os.readlink(launcher)) == expected_link:
            launcher.unlink()
        else:
            preserved.append(launcher)
    elif launcher.exists() or launcher.is_symlink():
        preserved.append(launcher)

    for release in sorted(releases.iterdir()) if releases.is_dir() else ():
        if GENERATION_NAME.fullmatch(release.name) and retire_generation(release, scope):
            preserved.append(release)
    remove_empty_directory(releases)
    return installed, preserved
