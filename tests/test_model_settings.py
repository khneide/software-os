import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


READER = Path(__file__).resolve().parents[1] / "skills/software-os/scripts/model_settings.py"
THREAD = "019ad756-49dc-7b39-a360-4573ae7302ab"
OTHER_THREAD = "019ad756-49dc-7b39-a360-4573ae7302ba"
MARKER = "software-os-model-" + "a2" * 16
CALL = {
    "type": "custom_tool_call", "name": "exec", "call_id": "call-1",
    "input": f'await tools.exec_command({{cmd: "python3 -B model_settings.py {MARKER}"}})',
}
UNKNOWN = {"model": None, "reasoning_effort": None}


def event(kind, **payload):
    return {"type": kind, "payload": payload}


class ModelSettingsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.profile = Path(temporary.name)
        self.directory = self.profile / "sessions/2026/12/06"
        self.directory.mkdir(parents=True)
        self.rollout = self.directory / f"rollout-2026-12-06T10-00-00-{THREAD}.jsonl"
        self.metadata = event("session_meta", id=THREAD, cli_version="0.174.0", source="cli")
        self.start = event("event_msg", type="task_started", turn_id="turn-1")
        self.context = event("turn_context", turn_id="turn-1", model="gpt-6.2-sol", effort="medium")
        self.call = event("response_item", **CALL)
        self.records = [self.metadata, self.start, self.context, self.call]

    def write(self, records, path=None):
        (path or self.rollout).write_text("".join(json.dumps(record) + "\n" for record in records),
                                         encoding="utf-8")

    def read(self, thread=THREAD, marker=MARKER):
        environment = {**os.environ, "CODEX_HOME": str(self.profile)}
        if thread is None:
            environment.pop("CODEX_THREAD_ID", None)
        else:
            environment["CODEX_THREAD_ID"] = thread
        result = subprocess.run(
            [sys.executable, "-B", str(READER), marker], env=environment,
            capture_output=True, text=True, check=True, timeout=5,
        )
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def test_current_call_in_invoking_thread(self):
        self.write(self.records)
        self.write(
            [event("session_meta", id=OTHER_THREAD, cli_version="0.174.0", source="cli"),
             self.start, event("turn_context", turn_id="turn-1", model="gpt-6.2-astra", effort="xhigh"), self.call],
            self.directory / f"rollout-2026-12-06T10-00-00-{OTHER_THREAD}.jsonl",
        )
        self.assertEqual(self.read(), {"model": "gpt-6.2-sol", "reasoning_effort": "medium"})
        self.assertEqual(self.read(None), UNKNOWN)

    def test_verified_fields_are_independent(self):
        for context, expected in [
            ({"model": "gpt-6.2-sol"}, {**UNKNOWN, "model": "gpt-6.2-sol"}),
            ({"effort": "medium", "model": ["unknown"]}, {**UNKNOWN, "reasoning_effort": "medium"}),
        ]:
            with self.subTest(context=context):
                self.write([self.metadata, self.start, event("turn_context", turn_id="turn-1", **context), self.call])
                self.assertEqual(self.read(), expected)

    def test_stale_or_ambiguous_call_is_unknown(self):
        for extra in [
            [event("event_msg", type="task_started", turn_id="turn-2")],
            [event("event_msg", type="task_complete", turn_id="turn-1")],
            [event("event_msg", type="turn_aborted", turn_id="turn-1")],
            [event("response_item", type="custom_tool_call_output", call_id="call-1")],
            [event("response_item", **{**CALL, "call_id": "call-2"})],
            [event("turn_context", turn_id="turn-1", model="gpt-6.2-astra")],
        ]:
            with self.subTest(extra=extra):
                self.write(self.records + extra)
                self.assertEqual(self.read(), UNKNOWN)
        self.write(self.records)
        self.assertEqual(self.read(marker="software-os-model-" + "01" * 16), UNKNOWN)

    def test_current_turn_requires_matching_context_and_tool_call(self):
        for records in [
            [self.metadata, self.start, self.call],
            [self.metadata, self.start, event("turn_context", turn_id="turn-2", model="gpt-6.2-sol"), self.call],
            [self.metadata, self.start, self.context,
             event("response_item", type="message", content=CALL["input"])],
            [self.metadata, self.context, self.call],
        ]:
            with self.subTest(records=records):
                self.write(records)
                self.assertEqual(self.read(), UNKNOWN)

    def test_wrong_thread_version_or_missing_record_is_unknown(self):
        self.assertEqual(self.read(), UNKNOWN)
        for metadata in [
            {**self.metadata["payload"], "id": OTHER_THREAD},
            {**self.metadata["payload"], "cli_version": "0.175.0"},
            {**self.metadata["payload"], "source": "other-client"},
        ]:
            with self.subTest(metadata=metadata):
                self.write([event("session_meta", **metadata), *self.records[1:]])
                self.assertEqual(self.read(), UNKNOWN)

    def test_linked_and_ambiguous_paths_are_unknown(self):
        outside = self.profile / "rollout.jsonl"
        self.write(self.records, outside)
        self.rollout.symlink_to(outside)
        self.assertEqual(self.read(), UNKNOWN)
        self.rollout.unlink()
        self.write(self.records)
        self.write(self.records, self.rollout.with_name(f"rollout-2026-12-06T10-00-01-{THREAD}.jsonl"))
        self.assertEqual(self.read(), UNKNOWN)

    def test_unrecognized_record_shape_is_unknown(self):
        self.write(self.records + [event("response_item", type=[])])
        self.assertEqual(self.read(), UNKNOWN)


if __name__ == "__main__":
    unittest.main()
