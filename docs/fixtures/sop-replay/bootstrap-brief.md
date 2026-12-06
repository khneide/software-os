# Agreed portable equipment-loan brief

One volunteer coordinator currently keeps a paper log. They need to record equipment labels and due dates locally, then list loans due before a supplied calendar date. Same-day loans are due and become overdue the following day. Persist records across invocations. An empty result must be discernible.

Use Python's standard library and local SQLite on one coordinator's machine. Exercise the public command in subprocesses and isolate the database in temporary directories. Use local Markdown for project records.

As a separate follow-up, list due loans from a supplied date through that date plus a nonnegative number of days, including both endpoints. From December 5, 2026, a two-day window includes December 5 and 7, and excludes December 4 and 8. This slice requires first having working loan recording. Return tracking, personal details, reminders, and shared access are outside scope.
