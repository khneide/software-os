"""The acceptance receipt requires native reads from the generation in status."""

import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate_installation import InstallationEvaluationError, marker, verify_turn  # noqa: E402


class InstallationEvidenceTests(unittest.TestCase):
    workspace = Path("/software-os-evaluation")
    project = workspace / "project/nested/child"
    generation = workspace / "home/.agents/software-os/releases/global-a"
    entry = generation / "software-os/SKILL.md"
    tdd = generation / "software-os-upstream/tdd/SKILL.md"
    active = {
        "scope": "global", "mode": "stable", "content_sha256": "a" * 64,
        "revision": "b" * 40, "upstream_revision": "c" * 40, "path": str(generation),
    }

    def verify(self, tdd_path=None, revision=None, *, include_tdd=True):
        resolver = {
            **self.active, "entry": str(self.entry), "upstream_paths": {"tdd": str(self.tdd.parent)},
            "revision": revision or self.active["revision"],
        }
        invocation = [
            {"type": "command_execution", "command": "python3 -B resolve.py", "aggregated_output": json.dumps(resolver)},
            {"type": "command_execution", "command": f"cat '{self.entry}'", "aggregated_output": marker("A", "ENTRY")},
        ]
        if include_tdd:
            invocation.append({
                "type": "command_execution", "command": f"cat '{tdd_path or self.tdd}'",
                "aggregated_output": marker("A", "TDD"),
            })
        invocation.append({"type": "agent_message", "text": f"{marker('A', 'ENTRY')} {marker('A', 'TDD')}"})
        events = [{"type": "thread.started", "thread_id": "native-thread"}]
        events += [
            {"type": "item.completed", "item": {**item, "id": f"item_{index}", "exit_code": 0}}
            for index, item in enumerate(invocation)
        ]
        result = subprocess.CompletedProcess([], 0, "\n".join(json.dumps(item) for item in events))
        return verify_turn(result, self.workspace, self.project, {"effective": self.active}, "A", "A")

    def test_receipt_records_the_commands_that_actually_read_the_bundle(self):
        observed = self.verify()
        self.assertEqual(observed["resolver_item"], "item_0")
        self.assertEqual(observed["reads"]["tdd"]["item"], "item_2")
        self.assertEqual(observed["reads"]["tdd"]["path"], self.tdd.relative_to(self.workspace).as_posix())

    def test_agent_reply_cannot_substitute_for_a_native_read(self):
        with self.assertRaisesRegex(InstallationEvaluationError, "no successful Codex tool read"):
            self.verify(include_tdd=False)

    def test_tool_output_from_another_generation_cannot_substitute(self):
        with self.assertRaisesRegex(InstallationEvaluationError, "no successful Codex tool read"):
            self.verify(tdd_path=self.workspace / "other/software-os-upstream/tdd/SKILL.md")

    def test_resolver_must_report_the_version_from_status(self):
        with self.assertRaisesRegex(InstallationEvaluationError, "disagrees with status on revision"):
            self.verify(revision="d" * 40)
