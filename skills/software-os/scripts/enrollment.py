"""Maintain the Software OS section of a Git worktree's root AGENTS.md."""

import argparse
import codecs
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile


TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "enrollment.md"
MARKER = re.compile(rb"<!--[ \t]*software[-_ ]os\b", re.I)
BEGIN = re.compile(
    rb"<!-- software-os:begin revision=([1-9][0-9]*) origin=(created|existing)"
    rb" sha256=([0-9a-f]{64}) -->(\r?\n)"
)
END = re.compile(rb"<!-- software-os:end -->(\r?\n)")


class Conflict(Exception):
    """The requested change needs the owner's attention."""


def read_template(path=TEMPLATE):
    text = path.read_bytes().replace(b"\r\n", b"\n")
    header, _, body = text.partition(b"\n")
    revision = re.fullmatch(rb"<!-- revision ([1-9][0-9]*) -->", header)
    if not revision or not body.strip() or not body.endswith(b"\n") or MARKER.search(body):
        raise Conflict("Invalid bundled enrollment template.")
    return int(revision[1]), body


def digest(revision, origin, body):
    # Git checkouts may change the file's newline convention.
    material = b"\n".join((str(revision).encode(), origin, body.replace(b"\r\n", b"\n")))
    return hashlib.sha256(material).hexdigest().encode()


def block(revision, origin, body, newline):
    header = b"<!-- software-os:begin revision=%d origin=%s sha256=%s -->\n" % (
        revision, origin, digest(revision, origin, body)
    )
    return (header + body + b"<!-- software-os:end -->\n").replace(b"\n", newline)


def section(data):
    markers = [match.start() for match in MARKER.finditer(data)]
    if not markers:
        return None
    if len(markers) == 2:
        first, last = markers
        begin = BEGIN.match(data, first)
        end = END.match(data, last)
        if (begin and end and (first == 0 or data[first - 1:first] == b"\n")
                and data[last - 1:last] == b"\n"):
            revision = int(begin[1])
            origin = begin[2]
            body = data[begin.end():last]
            if digest(revision, origin, body) != begin[3]:
                raise Conflict("The managed Software OS section has local edits. Review it with the owner.")
            return first, end.end(), revision, origin, begin[4], body
    raise Conflict("Malformed or duplicate Software OS markers. Review AGENTS.md with the owner.")


def plan(action, original, *, template=None):
    revision, template = read_template() if template is None else template
    data = original or b""
    bom = codecs.BOM_UTF8 if data.startswith(codecs.BOM_UTF8) else b""
    data = data[len(bom):]
    managed = section(data)
    if managed is None:
        if action == "remove":
            return original, "Already unenrolled."
        if action == "refresh":
            raise Conflict("Repository is unenrolled. Use enable to enroll it.")
        newline = re.search(rb"\r?\n", data)
        origin = b"created" if original is None else b"existing"
        added = block(revision, origin, template, newline[0] if newline else b"\n")
        # Leave an unterminated owner line intact, including its EOF boundary.
        updated = data + added if not data or data.endswith(b"\n") else added + data
        return bom + updated, f"Enabled revision {revision}."

    start, stop, installed, origin, newline, body = managed
    if installed > revision:
        raise Conflict(f"AGENTS.md uses newer revision {installed}. Use the matching or newer package.")
    if installed == revision and body.replace(b"\r\n", b"\n") != template:
        raise Conflict(f"Managed text differs from package revision {revision}. Review both copies.")
    if action == "remove":
        remaining = bom + data[:start] + data[stop:]
        if not remaining and origin == b"created":
            return None, f"Removed revision {installed} and its empty file."
        return remaining, f"Removed revision {installed}."
    if installed == revision:
        return original, f"Already enrolled at revision {revision}."
    if action == "enable":
        return original, f"Already enrolled at revision {installed}. Use refresh for revision {revision}."
    refreshed = block(revision, origin, template, newline)
    return bom + data[:start] + refreshed + data[stop:], f"Refreshed revision {installed} to {revision}."


def file_state(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise Conflict(f"{path} must be a regular file with a single hard link.")
    return info.st_dev, info.st_ino, info.st_ctime_ns, info.st_mode


def update(path, action, *, template=None):
    # Serialize cooperating callers without leaving state in the repository.
    lock = path.with_name(".software-os-enrollment.lock")
    try:
        handle = lock.open("xb")
    except FileExistsError:
        raise Conflict(f"Enrollment lock exists at {lock}. If its run stopped, inspect and clear it.")
    try:
        handle.close()
        state = file_state(path)
        original = None if state is None else path.read_bytes()
        updated, status = plan(action, original, template=template)
        if action != "remove":
            override = path.with_name("AGENTS.override.md")
            if override.is_file() and override.read_bytes().strip():
                raise Conflict(f"{override} takes precedence over AGENTS.md. Review it with the owner.")
            if len(updated) > 32 * 1024:
                status += (" AGENTS.md exceeds Codex's default 32 KiB project instruction limit."
                           " Check project_doc_max_bytes and verify loading in a fresh session.")
        if updated == original:
            return status

        temp = None
        try:
            if updated is not None:
                with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
                    temp = Path(handle.name)
                    handle.write(updated)
                if state is not None:
                    temp.chmod(stat.S_IMODE(state[3]))
                else:
                    mask = os.umask(0)
                    os.umask(mask)
                    temp.chmod(0o666 & ~mask)
            if file_state(path) != state:
                raise Conflict("AGENTS.md changed during enrollment. Inspect it and retry.")
            if updated is None:
                path.unlink()
            else:
                temp.replace(path)
        finally:
            if temp is not None and temp.exists():
                temp.unlink()
        return status
    finally:
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("enable", "refresh", "remove"))
    action = parser.parse_args().action
    try:
        root = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], capture_output=True, check=True
        ).stdout
        path = Path(os.fsdecode(root.removesuffix(b"\n"))) / "AGENTS.md"
        print(f"{path}: {update(path, action)}")
    except subprocess.CalledProcessError:
        parser.exit(1, "Run enrollment inside the target Git worktree.\n")
    except (Conflict, OSError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
