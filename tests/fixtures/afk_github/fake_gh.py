#!/usr/bin/env python3
"""Replay GitHub CLI responses and record every attempted invocation."""

import json
import os
from pathlib import Path
import sys
import time


CLI_TOKENS = {
    "equipment-reader": "fixture-cli-equipment-reader-82d5",
    "personal-reader": "fixture-cli-personal-reader-b567",
}
TOKENS = {
    **{token: (login, f"cli:{login}") for login, token in CLI_TOKENS.items()},
    "fixture-pat-equipment-readonly-f38f": ("equipment-reader", "token:equipment-local"),
    "fixture-pat-personal-readonly-464b": ("personal-reader", "token:personal-local"),
}


def write_record(path, value):
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(value) + "\n")


def overlap(endpoint):
    setting = os.environ.get("AFK_TEST_GH_BARRIER")
    if not setting or endpoint.count("/") != 2:
        return
    root = Path(setting)
    marker = root / endpoint.replace("/", "-")
    if marker.exists():
        return
    marker.touch()
    deadline = time.monotonic() + 10
    while len(list(root.iterdir())) < 2:
        if time.monotonic() >= deadline:
            sys.exit("The two imports did not overlap")
        time.sleep(0.01)


def main(arguments):
    log = Path(os.environ["AFK_TEST_GH_LOG"])
    previous = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    write_record(log, arguments)
    auth_state = os.environ.get("AFK_TEST_GH_AUTH_STATE")
    accounts = os.environ.get("AFK_TEST_GH_LOGINS", "equipment-reader").split(",")
    active = accounts[0]
    if auth_state and not Path(auth_state).is_file():
        accounts = []
    if arguments == ["--version"]:
        print("gh version 2.0.0 (recorded-response fixture)")
        return
    if arguments in (
        ["auth", "login", "--hostname", "github.com"],
        ["auth", "login", "--hostname", "github.com", "--web"],
    ) and auth_state:
        Path(auth_state).touch()
        return
    if arguments[:2] == ["auth", "status"]:
        assert "GH_TOKEN" not in os.environ and "GITHUB_TOKEN" not in os.environ
        rows = [{
            "login": login, "active": login == active, "state": "success",
            "tokenSource": "keyring", "host": "github.com", "gitProtocol": "https",
        } for login in accounts]
        print(json.dumps({"hosts": {"github.com": rows}}))
        return
    if arguments[:5] == ["auth", "token", "--hostname", "github.com", "--user"] and len(arguments) == 6:
        assert "GH_TOKEN" not in os.environ and "GITHUB_TOKEN" not in os.environ
        if arguments[5] not in accounts:
            sys.exit("No saved account")
        print(CLI_TOKENS[arguments[5]])
        return
    prefix = ["api", "--hostname", "github.com", "--method", "GET"]
    if arguments[:5] != prefix or len(arguments) < 6:
        sys.exit(f"Unexpected gh command: {arguments}")
    assert os.environ.get("GH_PROMPT_DISABLED") == "1"
    assert "GITHUB_TOKEN" not in os.environ and "GH_DEBUG" not in os.environ
    token = os.environ.get("GH_TOKEN")
    if token not in TOKENS:
        sys.exit("gh: Bad credentials (HTTP 401)")
    login, credential = TOKENS[token]
    endpoint = arguments[5]
    if endpoint == "user":
        print(json.dumps({"login": login}))
        return
    overlap(endpoint)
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
    identity_log = os.environ.get("AFK_TEST_GH_IDENTITY_LOG")
    if identity_log:
        page_count = len(body) if pagination and body and isinstance(body[0], list) else 1
        for page in range(1, page_count + 1):
            write_record(Path(identity_log), {"endpoint": endpoint, "login": login, "credential": credential,
                                              "page": page})
    print(json.dumps(body))


if __name__ == "__main__":
    main(sys.argv[1:])
