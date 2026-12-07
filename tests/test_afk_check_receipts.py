from copy import deepcopy
from functools import partial
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import test_afk_coordinator as fixtures
from test_afk_handback import RecordingReviewer

import afk
import afk_coordinator as coordinator
from afk_bundle import capture, retain
from afk_handback import write_handback
from afk_recovery import resume
from afk_worker import local_git, write_receipt


INVALID_RESULTS = {
    "failed command": lambda first, second: [{**first, "exit_code": 7}, second],
    "Boolean exit status": lambda first, second: [{**first, "exit_code": False}, second],
    "reordered commands": lambda first, second: [second, first],
    "missing result": lambda first, second: [first],
}


class CheckReceiptTests(unittest.TestCase):
    setUp = fixtures.CoordinatorTests.setUp
    fail_checks = fixtures.CoordinatorTests.fail_checks
    read_state = fixtures.CoordinatorTests.read_state

    def approve_checks(self, *, schema=afk.CURRENT_SCHEMA):
        plan = json.loads(self.plan_file.read_text())
        plan["checks"].append([sys.executable, "-c", "pass"])
        self.plan_file.write_text(json.dumps(plan))
        self.definition = afk.resolve_definition(self.checkout, self.plan_file, schema_version=schema)
        self.approval = afk.definition_digest(self.definition)

    def launch(self, *, finalize=None):
        return coordinator.launch(
            self.checkout, self.plan_file, self.approval, self.adapter, finalize=finalize,
        )

    def resume(self, *, finalize=None):
        return resume(self.checkout, self.plan_file, self.approval, self.adapter, finalize=finalize)

    def write_journal(self, state):
        write_receipt(self.run_dir / "artifacts/run.json", state)

    def replace_results(self, worktree_name, corrupt):
        run_checks = self.adapter.run_checks

        def run(worktree, commands, artifacts, deadline, revision):
            receipt = run_checks(worktree, commands, artifacts, deadline, revision)
            if worktree.name == worktree_name:
                receipt["checks"] = corrupt(*receipt["checks"])
                write_receipt(artifacts / "checks.json", receipt)
            return receipt

        return patch.object(self.adapter, "run_checks", side_effect=run)

    def test_successful_receipt_requires_exact_types_and_fields(self):
        revision = self.base
        commands = self.definition["checks"]
        result = {"argv": commands[0], "exit_code": 0}
        receipt = {"revision": revision, "passed": True, "checks": [result]}
        self.assertTrue(afk.exact_check(receipt, revision, commands))
        other_revision = {"revision": "0" * len(revision)}
        for fields in (
            {"passed": 1}, {"passed": False}, other_revision, {"checks": []}, {"checks": [None]},
            {"checks": [{"argv": commands[0]}]}, {"checks": [{"exit_code": 0}]},
            {"checks": [{**result, "exit_code": 0.0}]},
            {"checks": [{**result, "argv": [*commands[0], "extra"]}]},
        ):
            with self.subTest(fields=fields):
                self.assertFalse(afk.exact_check({**receipt, **fields}, revision, commands))
        for field in receipt:
            with self.subTest(absent=field):
                self.assertFalse(afk.exact_check(
                    {key: value for key, value in receipt.items() if key != field}, revision, commands,
                ))

    def test_live_scheduling_rejects_inconsistent_success(self):
        for name, corrupt in INVALID_RESULTS.items():
            with self.subTest(case=name):
                self.setUp()
                self.approve_checks()
                with self.replace_results("a-1-candidate-checks", corrupt):
                    state = self.launch()
                self.assertEqual(state["status"], "paused")
                self.assertIn("did not verify the approved commands", state["reason"])
                self.assertEqual(state["tickets"]["b"]["attempts"], [])
                self.assertEqual(local_git(self.checkout, "rev-parse", self.integration_ref), self.base)
                self.assertEqual([entry[0] for entry in self.adapter.dispatches], ["a"])

    def test_recovery_rejects_inconsistent_success_in_verified_history(self):
        self.approve_checks()
        verified = self.launch()
        tip = verified["integration_sha"]
        dispatches = len(self.adapter.dispatches)
        for name, corrupt in INVALID_RESULTS.items():
            with self.subTest(case=name):
                state = deepcopy(verified)
                checks = state["tickets"]["a"]["attempts"][0]["integrated_checks"]
                checks["checks"] = corrupt(*checks["checks"])
                self.write_journal(state)
                reconciled = self.resume()
                self.assertEqual(reconciled["status"], "paused")
                self.assertIn("lacks exact verification", reconciled["reason"])
                self.assertEqual(local_git(self.checkout, "rev-parse", self.integration_ref), tip)
                self.assertEqual(len(self.adapter.dispatches), dispatches)

    def test_first_handback_rejects_inconsistent_success(self):
        for name, corrupt in INVALID_RESULTS.items():
            with self.subTest(case=name):
                self.setUp()
                self.approve_checks()
                reviewer = RecordingReviewer()
                finalize = partial(write_handback, plan_file=self.plan_file, reviewer=reviewer)
                with self.replace_results("final-checks-1", corrupt):
                    state = self.launch(finalize=finalize)
                self.assertEqual(state["status"], "tickets_verified")
                self.assertEqual(state["handback"]["status"], "awaiting_verification")
                self.assertIn("did not verify the approved commands", state["handback"]["reason"])
                self.assertEqual(reviewer.calls, [])

    def test_resume_reuses_only_exact_final_checks_for_all_definition_schemas(self):
        for schema in (1, 2, 3):
            with self.subTest(schema=schema):
                self.setUp()
                self.approve_checks(schema=schema)
                reviewer = RecordingReviewer()
                finalize = partial(write_handback, plan_file=self.plan_file, reviewer=reviewer)
                if schema in (1, 2):
                    for key in ("artifact_dir", "worktree_root"):
                        Path(self.definition[key]).mkdir(parents=True)
                    if schema == 2:
                        retain(self.run_dir, capture(self.checkout)[1])
                    self.write_journal(coordinator.new_state(self.definition, self.approval))
                    verified = self.resume(finalize=finalize)
                else:
                    verified = self.launch(finalize=finalize)
                self.assertEqual(verified["handback"]["status"], "verified")
                self.assertEqual(verified["definition"]["schema_version"], schema)
                self.assertEqual(self.resume(finalize=finalize), verified)
                tip = verified["integration_sha"]
                self.assertEqual(reviewer.calls, [(tip, tip)])

                old_attempt = verified["final_verification"][-1]
                old_attempt["checks"]["checks"][0]["exit_code"] = False
                self.write_journal(verified)
                rechecked = self.resume(finalize=finalize)
                self.assertEqual(rechecked["handback"]["status"], "verified")
                self.assertEqual(len(rechecked["final_verification"]), 2)
                self.assertEqual(reviewer.calls, [(tip, tip), (tip, tip)])
                self.assertTrue(afk.exact_check(
                    rechecked["final_verification"][-1]["checks"], tip, self.definition["checks"],
                ))
