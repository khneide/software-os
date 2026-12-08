import runpy
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_publication.py"
SCAN = runpy.run_path(str(SCRIPT))["scan_objects"]


class PublicationHistoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.git("init", "-q", "-b", "main")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.repo, *args]).strip()

    def commit(self, subject, email="123+fixture@users.noreply.github.com"):
        self.git("add", "-A")
        self.git("-c", "user.name=Fixture", "-c", f"user.email={email}",
                 "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
                 "commit", "-qm", subject)
        return self.git("rev-parse", "HEAD")

    def test_accepts_public_history_and_synthetic_test_inputs(self):
        location = self.repo / "tests" / "fixture.py"
        location.parent.mkdir()
        thread = "-".join(("01890000", "c001", "7001", "8001", "001200340056"))
        location.write_text(f'THREAD = "{thread}"\n')
        self.commit("Add test fixture")
        _, _, findings = SCAN(self.repo, "HEAD")
        self.assertEqual(findings, [])

    def test_deleted_receipts_and_old_metadata_are_still_detected(self):
        old = self.repo / "docs" / "fixtures" / "trial.log"
        old.parent.mkdir(parents=True)
        address = "tester@" + "mail.example.com"
        thread = "-".join(("01890000", "c001", "7001", "8001", "001200340056"))
        local = "/private/" + "tmp/private-evaluation/run"
        old.write_text(f"{thread}\n{local}\n")
        old_commit = self.commit("Record evaluation", email=address)
        old.unlink()
        self.commit("Remove evaluation output")
        _, _, findings = SCAN(self.repo, "HEAD")
        self.assertTrue(findings)
        self.assertTrue(all(item[0] == old_commit[:12].decode() for item in findings))
        self.assertEqual({item[2] for item in findings}, {
            "author or committer email outside the release allowlist",
            "credential or runtime artifact filename",
            "machine-local path",
            "timestamp-based session identifier",
        })
        self.assertNotIn(address, repr(findings))
        self.assertNotIn(thread, repr(findings))
