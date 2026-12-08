#!/usr/bin/env python3
"""Check the full history of one proposed release tip before publication."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


EMAIL = re.compile(rb"(?i)(?<![\w.+%-])[\w.+%-]+@[\w.-]+\.[a-z]{2,}\b")
PUBLIC_EMAIL = re.compile(rb"(?i)[\w.+%-]+@(?:users\.noreply\.github\.com|example\.invalid|localhost)")
SESSION = re.compile(rb"(?i)\b[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b")
HOST_PATH = re.compile(
    rb"(?<![\w/])(?:/(?:private/)?var/folders/|/private/tmp/|/tmp/(?:sdos-|software-os-|p-limit-scheduling-)|/Users/|/home/)"
    rb"[a-zA-Z0-9_][\w.-]*(?:/[\w.-]+)?"
)
RAW_RUN = re.compile(
    rb'(?i)(?:"(?:run_id|session_id|thread_id)"\s*:\s*"|\brun(?:\s+ID)?\s+`)(?!0{24})[0-9a-f]{32}(?=["`])'
)
RAW_RECEIPT = re.compile(
    rb'"(?:native_trace_sha256|trace_sha256|reader_response|stderr_excerpt|parent_reply|owner_reply)"\s*:'
)
ARTIFACT_PATH = re.compile(
    rb"(?i)(?:^|/)(?:auth\.json|\.env(?:\..*)?|id_(?:ed25519|ecdsa|rsa|dsa)|[^/]+\.(?:pem|key|p12|sqlite3?|db))(?:$|/)"
)
EVALUATION_LOG = re.compile(rb"(?i)(?:\.jsonl|\.log)$")
OBJECT_ENV = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1")
IDENTITY = re.compile(rb"(?m)^(?:author|committer) [^\n]*<([^<>\n]+)> \d+ [+-]\d{4}$")


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args], env=OBJECT_ENV, stderr=subprocess.PIPE)


def indicators(data, fixture=False):
    if any(not PUBLIC_EMAIL.fullmatch(value) for value in EMAIL.findall(data)):
        yield "email outside the release allowlist"
    if HOST_PATH.search(data):
        yield "machine-local path"
    if not fixture and SESSION.search(data):
        yield "timestamp-based session identifier"
    if not fixture and RAW_RUN.search(data):
        yield "recorded run identifier"


def location(path):
    """Show a useful path without printing values flagged by content checks."""
    path = EMAIL.sub(b"[email]", path)
    path = HOST_PATH.sub(b"[local-path]", path)
    path = SESSION.sub(b"[session-id]", path)
    return path.decode("utf-8", errors="replace")


def scan_objects(root, revision):
    commits = git(root, "rev-list", revision).splitlines()
    blobs = {}
    findings = []
    seen_paths = set()
    for commit in commits:
        label = commit[:12].decode()
        raw = git(root, "cat-file", "commit", commit)
        header, message = raw.split(b"\n\n", 1)
        identities = IDENTITY.findall(header)
        if len(identities) != 2 or any(not PUBLIC_EMAIL.fullmatch(email) for email in identities):
            findings.append((label, "commit metadata", "author or committer email outside the release allowlist"))
        findings.extend((label, "commit message", item) for item in indicators(message))
        for entry in git(root, "ls-tree", "-rz", commit).split(b"\0"):
            if not entry:
                continue
            meta, path = entry.split(b"\t", 1)
            _, kind, oid = meta.split()
            fixture = path.startswith(b"tests/fixtures/")
            if path not in seen_paths:
                seen_paths.add(path)
                description = location(path)
                findings.extend((label, description, item) for item in indicators(path, fixture))
                if ARTIFACT_PATH.search(path) or (not fixture and EVALUATION_LOG.search(path)):
                    findings.append((label, description, "credential or runtime artifact filename"))
            if kind == b"blob":
                blobs.setdefault(oid, {}).setdefault(path, label)

    command = ["git", "-C", root, "cat-file", "--batch"]
    with subprocess.Popen(command, env=OBJECT_ENV, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        for oid, paths in blobs.items():
            process.stdin.write(oid + b"\n")
            process.stdin.flush()
            actual, kind, size = process.stdout.readline().split()
            if actual != oid or kind != b"blob":
                raise ValueError("unexpected Git blob response")
            raw = process.stdout.read(int(size))
            if len(raw) != int(size) or process.stdout.read(1) != b"\n":
                raise ValueError("incomplete Git blob response")
            for path, label in paths.items():
                fixture = path.startswith(b"tests/")
                description = location(path)
                findings.extend((label, description, item) for item in indicators(raw, fixture))
                if path.startswith(b"docs/fixtures/") and path.endswith(b".json") and RAW_RECEIPT.search(raw):
                    findings.append((label, description, "raw evaluation receipt fields"))
        process.stdin.close()
        if process.wait():
            raise ValueError("Git could not read the full blob inventory")

    return len(commits), len(blobs), findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="HEAD", help="release ref or commit to check (default: HEAD)")
    parser.add_argument("--gitleaks", default="gitleaks", help="Gitleaks executable (default: gitleaks)")
    args = parser.parse_args()
    try:
        root = Path(git(".", "rev-parse", "--show-toplevel").decode().rstrip("\n"))
        if git(root, "rev-parse", "--is-shallow-repository").strip() != b"false":
            raise ValueError("fetch the full history before checking a release")
        revision = git(root, "rev-parse", "--verify", "--end-of-options", args.ref + "^{commit}").decode().strip()
        commits, blobs, findings = scan_objects(root, revision)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Publication check could not read the requested Git history: {exc}", file=sys.stderr)
        return 2

    for commit, path, reason in sorted(set(findings)):
        print(f"{commit}  {path}  {reason}", file=sys.stderr)

    scanner = shutil.which(args.gitleaks)
    if not scanner:
        print("Gitleaks is required. Install it or supply --gitleaks.", file=sys.stderr)
        return 2
    result = subprocess.run(
        [scanner, "git", str(root), "--log-opts=--full-history -m " + revision,
         "--redact=100", "--ignore-gitleaks-allow", "--max-decode-depth=4",
         "--max-archive-depth=2", "--no-banner"],
        check=False, env=OBJECT_ENV,
    )
    if findings or result.returncode:
        print(f"Publication check failed for {revision}.", file=sys.stderr)
        return 1
    print(f"Publication check passed for {revision} ({commits} commits, {blobs} blobs).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
