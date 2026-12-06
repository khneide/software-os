#!/usr/bin/env python3
"""Replay GitHub CLI responses and record every attempted invocation."""

import json
import os
from pathlib import Path
import sys


arguments = sys.argv[1:]
log = Path(os.environ["AFK_TEST_GH_LOG"])
previous = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
with log.open("a", encoding="utf-8") as stream:
    stream.write(json.dumps(arguments) + "\n")

if arguments == ["--version"]:
    print("gh version 2.0.0 (recorded-response fixture)")
    sys.exit(0)
auth_state = os.environ.get("AFK_TEST_GH_AUTH_STATE")
if arguments == ["auth", "login", "--hostname", "github.com"] and auth_state:
    Path(auth_state).touch()
    sys.exit(0)

prefix = ["api", "--hostname", "github.com", "--method", "GET"]
if arguments[:5] != prefix or len(arguments) < 6:
    sys.exit(f"Unexpected gh command: {arguments}")
if auth_state and not Path(auth_state).is_file():
    sys.exit("gh: To get started with GitHub CLI, please run: gh auth login")
endpoint = arguments[5]
recordings = json.loads(Path(os.environ["AFK_TEST_GH_RESPONSES"]).read_text(encoding="utf-8"))
if endpoint not in recordings:
    sys.exit(f"Unexpected GitHub endpoint: {endpoint}")
body = recordings[endpoint]
pagination = ["--paginate", "--slurp"] if isinstance(body, list) else []
if arguments[6:] != pagination:
    sys.exit(f"Unexpected pagination arguments: {arguments}")

overrides = json.loads(os.environ["AFK_TEST_GH_OVERRIDES"])
if endpoint in overrides:
    responses = overrides[endpoint]
    call = sum(record[5:6] == [endpoint] for record in previous)
    response = responses[call % len(responses)]
    if "error" in response:
        sys.exit(response["error"])
    body = response["body"]
print(json.dumps(body))
