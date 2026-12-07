# Approved equipment-loan behavior

Give the equipment coordinator a total saved-loan count, an overdue count on a selected date, and the path to the database the CLI uses.

Use `python3 -m equipment count` for the total. Count each saved loan once even if equipment labels repeat. Use `python3 -m equipment overdue --as-of YYYY-MM-DD --count` for the overdue count. Include only loans with dates strictly before the selected date. Preserve the required date, existing invalid-date handling, and default overdue list including its empty message. Successful counts print one integer followed by a newline. Empty counts print zero.

Use `python3 -m equipment data-path` to print the absolute path to the current working directory’s `loans.sqlite3`. This command must not create the file. Its result must match the database used by `add`.

Keep the SQLite schema and saved records. Test through public CLI subprocesses with real SQLite in temporary working directories. Include a README usage example for each command. Return tracking, borrower details, shared access, storage configuration, and database migrations are out of scope.

The owner approved three independent slices with no blockers. Ticket 01 covers total count, ticket 02 covers overdue count, and ticket 03 covers data location.
