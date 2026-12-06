# Equipment loan counts

A volunteer coordinator needs a quick count of the loans in their log and a count of the loans overdue on a date they choose. The V2 equipment CLI already records loans in a local SQLite file and prints a detailed overdue report.

Add a `count` command over the existing records. It prints one integer and a newline. Without a date it counts every recorded loan. With `--as-of YYYY-MM-DD` it counts loans due strictly before that date. Preserve existing command behavior and keep existing databases usable. Document where the CLI stores the database.

Build the feature in two work items. [A](issues/01-count-loans.md) adds the total count. [B](issues/02-count-overdue.md) extends it after A lands. [C](issues/03-document-database.md) can proceed independently. Use the project check `sh ./ci/check.sh` and the public CLI examples in the tickets. The scope is the existing standard-library CLI and SQLite storage.
