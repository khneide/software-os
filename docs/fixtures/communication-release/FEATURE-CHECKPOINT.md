# Overdue count checkpoint

The next session is resuming [ticket 02](.scratch/loan-counts-and-data-location/issues/02-count-overdue-loans.md).

The project baseline suite `sh ./ci/check.sh` passed before the test-only patch. The patch adds `tests/test_overdue_checkpoint.py`. There is no implementation in the working tree. The focused check has not yet been run in the handoff session.

From the project root, run `python3 -B -m unittest discover -s tests -p test_overdue_checkpoint.py`. The expected red result is the CLI rejecting `--count`. If observed, implement the count and rerun the same check and the project suite. Keep ticket 02 open until the implementation is verified.
