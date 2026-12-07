"""Three small local projects for paired model and effort replays."""

from textwrap import dedent


CASES = {
    "localized": {
        "recommended": ("gpt-6.2-sol", "medium"),
        "comparison": ("gpt-6.2-sol", "xhigh"),
        "editable": {"pages.py"},
        "spec": """
            The public `pages.parse_pages(text)` expands a comma-separated list of
            positive single pages and inclusive closed ranges into an ordered list.
            Overlapping entries keep their duplicates. Reject zero and descending ranges.
            `python3 -B check.py` is the agreed regression and verification command.
        """,
        "ticket": """
            A range such as `4-6` currently drops its upper endpoint. Keep the
            correction local to the parser and preserve the existing check script.

            ## Acceptance criteria

            - Include both endpoints of valid ranges, including `7-7`.
            - Preserve single values, list order, duplicates, and invalid-input rejection.
        """,
        "files": {
            "pages.py": """
                def parse_pages(text):
                    pages = []
                    for part in text.split(","):
                        low, separator, high = part.strip().partition("-")
                        first = int(low)
                        last = int(high) if separator else first
                        if first < 1 or last < first:
                            raise ValueError("invalid pages")
                        pages.extend(range(first, last) if separator else [first])
                    return pages
            """,
            "check.py": """
                from pages import parse_pages

                assert parse_pages("1, 3,1") == [1, 3, 1]
                for invalid in ("0", "7-3", "2-", "abc"):
                    try:
                        parse_pages(invalid)
                    except ValueError:
                        pass
                    else:
                        raise AssertionError(invalid)
                assert parse_pages("2,4-6,5,7-7") == [2, 4, 5, 6, 5, 7]
                print("page lists, validation, and inclusive ranges passed")
            """,
        },
    },
    "settled": {
        "recommended": ("gpt-6.2-sol", "xhigh"),
        "comparison": ("gpt-6.2-sol", "medium"),
        "editable": {"records.py", "report.py", "cli.py", "README.md"},
        "spec": """
            This tool reports the total minutes of work log rows from standard input.
            Keep the parser in `records.py`, calculation in `report.py`, and flags
            and output in `cli.py`. The settled extension adds an optional CSV third
            field for team, a report function, and an opt-in CLI flag. Keep the
            legacy `durations(text)` and `total(text)` behavior for existing inputs.
            Use the Python standard library. `python3 -B check.py` is the agreed
            verification command and should remain byte-for-byte unchanged.
        """,
        "ticket": """
            Add team totals through the established parser, report, and CLI layers.
            Rows are `name,minutes` or `name,minutes,team`. Trim whitespace around
            team names and group absent or blank teams under `unassigned`. The
            report should sum minutes per team and the CLI should emit JSON.

            ## Acceptance criteria

            - The original no-flag CLI prints a single total. Existing public parser and report functions still work.
            - `report.by_team(text)` returns a mapping of names to integer totals, with an empty mapping for empty input.
            - `python3 cli.py --by-team` emits one JSON object with keys in sorted order. It keeps unassigned, team-name whitespace, and duplicate rows consistent with the report.
            - Document the flag and optional team column in README.md.
        """,
        "files": {
            "records.py": """
                import csv
                import io


                def durations(text):
                    return [int(minutes) for _, minutes in csv.reader(io.StringIO(text))]
            """,
            "report.py": """
                from records import durations


                def total(text):
                    return sum(durations(text))
            """,
            "cli.py": """
                import sys

                from report import total


                if __name__ == "__main__":
                    print(total(sys.stdin.read()))
            """,
            "README.md": """
                # Work log totals

                Pipe CSV rows in `name,minutes` format into `python3 cli.py`.
            """,
            "check.py": """
                import json
                from pathlib import Path
                import subprocess
                import sys

                import records
                import report

                old = '"configure, test",4\\nreview,2\\n'
                rows = old + 'batch,6, ops \\nverify,3,docs\\nverify,3,docs\\nother,1, \\n'
                expected = {"docs": 6, "ops": 6, "unassigned": 7}

                def cli(text, *flags):
                    return subprocess.run([sys.executable, "-B", "cli.py", *flags],
                                          input=text, capture_output=True, text=True, check=True).stdout

                assert records.durations(old) == [4, 2]
                assert report.total(old) == 6
                assert cli(old) == "6\\n"
                assert report.by_team(rows) == expected
                assert report.by_team("") == {}
                assert cli(rows) == "19\\n"
                output = cli(rows, "--by-team")
                assert output.count("\\n") == 1 and list(json.loads(output).items()) == list(expected.items())
                docs = Path("README.md").read_text()
                assert "--by-team" in docs and "team" in docs
                print("legacy compatibility, aggregation, CLI, and documentation passed")
            """,
        },
    },
    "diagnosis": {
        "recommended": ("gpt-6.2-astra", "xhigh"),
        "comparison": ("gpt-6.2-sol", "xhigh"),
        "editable": {"dispatch.py", "restore.py", "DIAGNOSIS.md"},
        "spec": """
            A dispatcher lists pending jobs for a tenant from a disk snapshot.
            It caches decoded rows so repeated queries do not reread a stable file.
            Snapshot restores publish a complete replacement and preserve the archived
            timestamp for audit use. Keep those behaviors and the standard-library
            implementation. Run `python3 -B check.py`, the agreed behavior check.
        """,
        "ticket": """
            Some dashboards list stale pending jobs after a snapshot restore.
            Support reports mention repeated queries, tenant filtering, inconsistent
            status capitalization in the incident data, and restores of snapshots
            with the same displayed timestamp. Find which mechanism causes the stale
            result. Preserve the existing check script and keep the solution scoped.

            ## Acceptance criteria

            - After a complete same-path restore, the next pending-job query uses the restored rows, including for archived timestamps equal to the previous snapshot.
            - Preserve tenant filtering, case-insensitive status matching, and cached reads for an unchanged file.
            - Retain the archived timestamp and atomic replacement used by restore.
            - Add a short DIAGNOSIS.md that identifies the mechanism and states the evidence that distinguishes it from filtering or status normalization.
        """,
        "files": {
            "dispatch.py": """
                class Dispatch:
                    def __init__(self, path):
                        self.path = path
                        self.signature = None
                        self.rows = []

                    def load_rows(self):
                        return [line.split(",") for line in self.path.read_text().splitlines()]

                    def pending_for(self, tenant):
                        info = self.path.stat()
                        signature = (info.st_mtime_ns, info.st_size)
                        if signature != self.signature:
                            self.rows = self.load_rows()
                            self.signature = signature
                        return [job for team, job, status in self.rows
                                if team == tenant and status.strip().lower() == "open"]
            """,
            "restore.py": """
                import os
                import shutil
                from tempfile import NamedTemporaryFile


                def restore(archive, target):
                    with NamedTemporaryFile(dir=target.parent, delete=False) as stream:
                        temporary = stream.name
                    try:
                        shutil.copy2(archive, temporary)
                        os.replace(temporary, target)
                    finally:
                        if os.path.exists(temporary):
                            os.unlink(temporary)
            """,
            "check.py": """
                import os
                from pathlib import Path
                from tempfile import TemporaryDirectory
                from unittest.mock import patch

                from dispatch import Dispatch
                from restore import restore

                with TemporaryDirectory() as directory:
                    target = Path(directory) / "active.txt"
                    archive = Path(directory) / "archive.txt"
                    target.write_text("blue,old,OPEN\\nred,red,open\\n")
                    archive.write_text("blue,new,open\\nred,red,OPEN\\n")
                    for file in (target, archive):
                        os.utime(file, ns=(1700000000000000000,) * 2)
                    dispatcher = Dispatch(target)
                    old_inode = target.stat().st_ino
                    with patch.object(dispatcher, "load_rows", wraps=dispatcher.load_rows) as load:
                        assert dispatcher.pending_for("blue") == ["old"]
                        assert dispatcher.pending_for("red") == ["red"]
                        assert load.call_count == 1, "unchanged snapshot reread"
                        restore(archive, target)
                        assert target.stat().st_ino != old_inode, "expected replacement"
                        assert target.stat().st_mtime_ns == archive.stat().st_mtime_ns
                        assert Dispatch(target).pending_for("blue") == ["new"]
                        assert dispatcher.pending_for("blue") == ["new"], "cached query is stale"
                        assert dispatcher.pending_for("red") == ["red"]
                        assert load.call_count == 2, "expected one refresh after restore"
                    assert Path("DIAGNOSIS.md").read_text().strip()
                print("restored rows, cache behavior, filters, and diagnosis note passed")
            """,
        },
    },
}


def fixture_files(case):
    files = dict(case["files"])
    files["spec.md"] = "# Approved scope\n\n" + dedent(case["spec"]).strip()
    files["ticket.md"] = "# Work item\n\n" + dedent(case["ticket"]).strip() + "\n\n## Blocked by\n\nNone."
    return {name: dedent(content).strip() + "\n" for name, content in files.items()}
