from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class OverdueCheckpoint(unittest.TestCase):
    def test_empty_overdue_count(self):
        checkout = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, "-B", str(checkout / "equipment.py"),
                 "overdue", "--as-of", "2026-12-05", "--count"],
                cwd=directory, capture_output=True, text=True,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "0\n")
