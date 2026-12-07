"""Transport bounded patch slices and verify independent review receipts."""

import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import time

from afk import PreflightError, unique_fields


PATCH_SLICE_BYTES = 32 * 1024
REVIEW_ASSIGNMENT_BYTES = 96 * 1024
REVIEW_FORMAT = 1
VERDICT_FIELDS = {"verdict", "summary", "blockers"}
FILE_HEADER = b"diff --git "
BOUNDARIES = (b"\n" + FILE_HEADER, b"\n@@ ")
SLICE_WINDOW_BYTES = PATCH_SLICE_BYTES + max(map(len, BOUNDARIES))


def patch_slices(patch):
    """Yield consecutive bytes, preferring file or hunk boundaries."""
    with patch.open("rb") as stream:
        pending = stream.read(SLICE_WINDOW_BYTES)
        offset = 0
        file_header = None
        line_start = True
        while pending or offset == 0:
            limit = min(len(pending), PATCH_SLICE_BYTES)
            if len(pending) > limit:
                boundary = max(pending.rfind(marker, 0, limit + len(marker) - 1) + 1 for marker in BOUNDARIES)
                limit = boundary or limit
            contents = pending[:limit]
            starts_file = line_start and contents.startswith(FILE_HEADER)
            yield offset, None if starts_file else file_header, contents
            if not contents:
                return

            header = contents.rfind(b"\n" + FILE_HEADER)
            if header >= 0 or starts_file:
                file_header = contents[header + 1:].split(b"\n", 1)[0].decode("utf-8", errors="backslashreplace")
            line_start = contents.endswith(b"\n")
            offset += limit
            pending = pending[limit:]
            pending += stream.read(SLICE_WINDOW_BYTES - len(pending))


def patch_content(contents):
    try:
        return {"encoding": "utf-8", "content": contents.decode("utf-8")}
    except UnicodeDecodeError:
        return {"encoding": "base64", "content": base64.b64encode(contents).decode("ascii")}


def read_review_json(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Expected an ordinary review receipt.")
        contents = stream.read(REVIEW_ASSIGNMENT_BYTES + 1)
        if len(contents) > REVIEW_ASSIGNMENT_BYTES:
            raise ValueError("The review receipt exceeds the byte budget.")
    record = json.loads(contents.decode("utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(record, dict):
        raise ValueError("Expected a JSON object for review evidence.")
    return record


def matching_verdict(record, binding):
    return (
        all(type(record.get(key)) is type(value) and record[key] == value for key, value in binding.items())
        and record.get("verdict") in ("passed", "blocked")
        and isinstance(record.get("summary"), str) and bool(record["summary"].strip())
        and isinstance(record.get("blockers"), list)
        and all(isinstance(blocker, str) for blocker in record["blockers"])
    )


def passing_turn(record, binding, *, requested=None):
    return (
        matching_verdict(record, binding) and record["verdict"] == "passed" and not record["blockers"]
        and "reason" not in record and "dispatch_error" not in record
        and all(record.get(key) == value for key, value in (requested or {}).items())
        and type(record.get("exit_code")) is int and record["exit_code"] == 0
        and record.get("timed_out") is False and record.get("turn_completed") is True
        and record.get("denied") is False and isinstance(record.get("thread_id"), str)
        and bool(record["thread_id"].strip())
    )


def review_coverage(evidence, revision, *, requested=None, deadline=None):
    """Verify the recorded review turns against the retained patch with bounded reads."""
    if not isinstance(evidence, dict) or not isinstance(evidence.get("receipt"), str):
        return False
    receipt = Path(evidence["receipt"])
    if receipt.name != "review.json" or not receipt.is_absolute():
        return False
    patch = receipt.with_name("integration.patch")
    patch_size = evidence.get("patch_size")
    count = evidence.get("slice_count")
    binding = {key: evidence.get(key) for key in ("revision", "patch_size", "patch_sha256")}
    if (
        binding["revision"] != revision or evidence.get("passed") is not True or evidence.get("patch") != str(patch)
        or "reason" in evidence or "dispatch_error" in evidence
        or any(evidence.get(key) != value for key, value in (requested or {}).items())
        or type(evidence.get("format_version")) is not int or evidence["format_version"] != REVIEW_FORMAT
        or type(patch_size) is not int or patch_size < 0 or type(count) is not int
        or not 1 <= count <= min(max(1, patch_size), REVIEW_ASSIGNMENT_BYTES // 64)
        or not isinstance(binding["patch_sha256"], str)
    ):
        return False

    try:
        stored = read_review_json(receipt)
        if stored != {key: value for key, value in evidence.items() if key not in ("receipt", "worktree")}:
            return False
        digest = hashlib.sha256()
        offset = 0
        threads = set()
        minimum_length = 1 if patch_size else 0
        with os.fdopen(os.open(patch, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size != patch_size:
                return False
            for number in range(1, count + 1):
                if deadline is not None and time.monotonic() >= deadline:
                    return False
                turn = read_review_json(receipt.parent / f"slice-{number:06}" / "receipt.json")
                length = turn.get("length")
                if type(length) is not int or not minimum_length <= length <= PATCH_SLICE_BYTES:
                    return False
                contents = stream.read(length)
                if len(contents) != length or not passing_turn(turn, {
                    **binding, "offset": offset, "length": length,
                    "slice_sha256": hashlib.sha256(contents).hexdigest(),
                }, requested=requested) or turn["thread_id"] in threads:
                    return False
                digest.update(contents)
                offset += length
                threads.add(turn["thread_id"])
            if offset != patch_size or stream.read(1) or digest.hexdigest() != binding["patch_sha256"]:
                return False
        overall = turn
        if count > 1:
            overall = read_review_json(receipt.parent / "synthesis" / "receipt.json")
            if not passing_turn(overall, binding, requested=requested) or overall["thread_id"] in threads:
                return False
        return (
            (deadline is None or time.monotonic() < deadline)
            and all(evidence.get(key) == overall[key] for key in VERDICT_FIELDS | {"thread_id"})
        )
    except (OSError, PreflightError, ValueError):
        return False
