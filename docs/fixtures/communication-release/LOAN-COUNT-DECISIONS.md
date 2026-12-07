# Approved overdue count decisions

An equipment coordinator needs the number of saved loan records due strictly before a selected date. Add `python3 -m equipment overdue --as-of YYYY-MM-DD --count` and print one integer with a trailing newline on success. A loan due on the selected date is excluded. With one loan each due December 4, 5 and 6, 2026, December 5 returns 1 and December 4 returns 0. Zero is a successful result, including an empty database.

Keep the required date, existing date validation, and existing list output, including the no-match message, when `--count` is absent. Reuse the SQLite data and schema. The owner approved public CLI subprocess tests with real SQLite in temporary directories and a README usage example. Other commands and storage behavior are outside this ticket. This ticket is independent and ready for an agent.
