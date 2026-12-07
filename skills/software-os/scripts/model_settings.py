"""Read the invoking Codex CLI turn's selected settings when the rollout attests the call."""

import argparse
import json
import os
from pathlib import Path
import re
import stat


CLI_VERSION = "0.174.0"
THREAD_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
MARKER = re.compile(r"software-os-model-[0-9a-f]{32}")
SETTING = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}")
UNKNOWN = {"model": None, "reasoning_effort": None}
TOOL_INPUTS = {"custom_tool_call": "input", "function_call": "arguments"}
TOOL_OUTPUTS = {"custom_tool_call_output", "function_call_output"}
TERMINAL_EVENTS = {"task_complete", "turn_aborted"}


def record(line):
    envelope = json.loads(line)
    if not isinstance(envelope, dict) or not isinstance(envelope.get("payload"), dict):
        raise ValueError("Unrecognized rollout record")
    kind, payload = envelope.get("type"), envelope["payload"]
    if not isinstance(kind, str) or (kind in ("event_msg", "response_item")
                                     and not isinstance(payload.get("type"), str)):
        raise ValueError("Unrecognized rollout record type")
    return kind, payload


def setting(value):
    return value if isinstance(value, str) and SETTING.fullmatch(value) else None


def observe(stream, thread, marker):
    kind, metadata = record(stream.readline())
    if (kind != "session_meta" or metadata.get("id") != thread
            or metadata.get("cli_version") != CLI_VERSION or metadata.get("source") != "cli"):
        return UNKNOWN

    exact_marker = re.compile(r"(?<![\w-])" + re.escape(marker) + r"(?![\w-])")
    active_turn = context = call_context = call_id = None
    contexts = 0
    for line in stream:
        kind, payload = record(line)
        event = payload.get("type")
        if kind == "event_msg" and event == "task_started":
            active_turn = payload.get("turn_id")
            if not isinstance(active_turn, str) or not active_turn:
                return UNKNOWN
            context, contexts = None, 0
        elif kind == "event_msg" and event in TERMINAL_EVENTS:
            active_turn = context = None
        elif kind == "turn_context":
            contexts += 1
            context = payload if contexts == 1 and active_turn and payload.get("turn_id") == active_turn else None
        elif kind == "response_item":
            if call_id and event in TOOL_OUTPUTS and payload.get("call_id") == call_id:
                return UNKNOWN
            tool_input = payload.get(TOOL_INPUTS.get(event))
            if (payload.get("name") in ("exec", "exec_command")
                    and isinstance(tool_input, str) and "model_settings.py" in tool_input
                    and exact_marker.search(tool_input)):
                if call_id or context is None or not isinstance(payload.get("call_id"), str) or not payload["call_id"]:
                    return UNKNOWN
                call_context, call_id = context, payload["call_id"]

    if not call_id or not active_turn or context is not call_context:
        return UNKNOWN
    return {"model": setting(context.get("model")), "reasoning_effort": setting(context.get("effort"))}


def active_settings(marker):
    thread = os.environ.get("CODEX_THREAD_ID", "")
    if not THREAD_ID.fullmatch(thread) or not MARKER.fullmatch(marker):
        return UNKNOWN
    try:
        profile = os.environ.get("CODEX_HOME")
        root = (Path(profile) if profile else Path.home() / ".codex").resolve()
        paths = list(root.glob(f"sessions/*/*/*/rollout-*-{thread}.jsonl"))
        if len(paths) != 1 or paths[0].resolve() != paths[0]:
            return UNKNOWN
        with os.fdopen(os.open(paths[0], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), encoding="utf-8") as stream:
            if stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return observe(stream, thread, marker)
    except (OSError, RuntimeError, ValueError):
        pass
    return UNKNOWN


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("marker", help="Fresh literal invocation marker in this tool call")
    print(json.dumps(active_settings(parser.parse_args().marker), sort_keys=True))


if __name__ == "__main__":
    main()
