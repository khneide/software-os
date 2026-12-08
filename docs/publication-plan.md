# Software OS publication

Published revisions retain the development timeline, contributor attribution, public fixtures, and verification outcomes. The evaluation reports describe the builds tested at the time. Upstream pins and checked fixture revisions identify the reproducible inputs.

The development archive holds the original evaluation logs and publication records. Start with the [README](../README.md) for the current checkout and installation procedure.

## Check a proposed release

From a full checkout, install Gitleaks and run the publication check against the exact commit you intend to push.

```sh
python3 -B scripts/check_publication.py --ref main
python3 -B -m unittest discover -s tests
```

The publication check reads every reachable commit, historical path, and distinct file version for the chosen ref. It checks Git attribution, machine-local paths, session and run identifiers, and raw evaluation record formats. It then runs Gitleaks in Git mode. It reports the commit, file, and category of a finding without printing the matching value. Check any project-specific private identifiers against the same history with a list kept outside the checkout.

Keep replay inputs and synthetic fixtures in the repository. Publish the outcome of each evaluation and retain its detailed logs, session records, and internal review evidence in the development archive. A deletion at the tip leaves earlier versions in the history, so rerun the publication check after any history correction. Run the same check in a fresh clone before pushing the approved branch.
