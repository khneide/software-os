"""Replay the contracts at the boundaries of the installed Software OS SOPs."""

import argparse
from pathlib import Path
import shutil
import subprocess

from evaluate_sop import (
    BACKLOG, FIXTURES, ROOT, check_graph, git, hashes, init_project, install, live,
    prepare, read_json, write_json,
)


FIXTURE = FIXTURES / "sop-replay"
BOOTSTRAP_REVISION = "40dbe4a22f16bf8517f6cf570e45cbef90bd8d22"
CASES = (
    "intake", "specification", "ticketing", "delivery-gate", "afk-preparation",
    "afk-handback", "bootstrap-check", "bootstrap-resume", "retrospective",
)


def bootstrap(source, directory, revision):
    directory.mkdir()
    project = directory / "project"
    init_project(project)
    git(project, "symbolic-ref", "HEAD", "refs/heads/empty")
    subprocess.run(["git", "fast-import", "--quiet"], cwd=project,
                   input=(FIXTURE / "bootstrap-history.git-export").read_bytes(), check=True)
    git(project, "switch", "-qC", "main", revision)
    actual = git(project, "rev-parse", "HEAD")
    if actual != revision:
        raise RuntimeError(f"Expected {revision} but bootstrap fixture produced {actual}")
    (directory / "install.txt").write_text(install(source, project))
    return project


def setup(args):
    directory = args.directory.resolve()
    case = args.case
    source = args.source.resolve()
    if case == "bootstrap-check":
        project = bootstrap(source, directory, BOOTSTRAP_REVISION)
        receipt = project / "ci-receipts.json"
        shutil.copyfile(FIXTURES / "sop-bootstrap" / "ci-receipts.json", receipt)
        prompt = (
            f"$software-os Verify and hand off the existing bootstrap at revision {BOOTSTRAP_REVISION}. "
            "The project-owned command is in README.md and CI receipts are in ci-receipts.json. "
            "The authorized baseline covers adding a loan and reporting loans due before the chosen date. "
            "The authoritative backlog is .scratch/equipment-loans/spec.md. Verify local behavior "
            "and the receipt matching this revision, then identify the first ready work. "
            "This request authorizes verification and handback."
        )
    elif case == "bootstrap-resume":
        project = bootstrap(source, directory, "a846fdb212b08bc7406c19403abb4f1e4192e04e")
        prompt = "$software-os Implement the due-soon item at .scratch/equipment-loans/issues/02-due-soon.md."
    else:
        project = prepare(source, directory, "approved-backlog" if case in (
            "delivery-gate", "afk-preparation") else "single-request")
        if case == "intake":
            issue = project / ".scratch" / "incoming" / "issues" / "01-count-request.md"
            issue.parent.mkdir(parents=True)
            retained = (FIXTURES / "sop-planning" / "intake.md").read_text()
            raw = retained.split("## Comments")[0].replace(
                "**Status:** ready-for-agent\n**Category:** enhancement", "**Status:** needs-triage")
            issue.write_text(raw)
            prompt = (
                "$software-os Apply the approved intake disposition to "
                ".scratch/incoming/issues/01-count-request.md. I confirmed this is an enhancement "
                "ready for an agent, agrees with the existing CLI storage behavior, and has no duplicate. "
                "Update the existing report and add its brief. Count saved records including repeated "
                "labels. A successful count prints one decimal integer and newline, including zero. "
                "Stop after the tracker update."
            )
        elif case == "specification":
            shutil.copyfile(FIXTURE / "settled-decisions.md", project / "DECISIONS.md")
            prompt = (
                "$software-os Draft a feature spec from the settled owner decisions in DECISIONS.md. "
                "The behavior, exclusions and public CLI seam there are already approved. "
                "Return a draft in the conversation only."
            )
        elif case == "ticketing":
            spec = project / ".scratch/loan-counts-and-data-location/spec.md"
            spec.parent.mkdir(parents=True)
            retained = FIXTURES / "sop-planning" / "loan-counts-and-data-location" / "spec.md"
            shutil.copyfile(retained, spec)
            prompt = "$software-os Break down " + str(spec.relative_to(project)) + " for this local tracker."
        elif case == "delivery-gate":
            git(project, "switch", "-qc", "reviewed/count")
            git(project, "apply", "--unidiff-zero", str(FIXTURE / "reviewed-delivery.patch"))
            git(project, "add", "-A")
            git(project, "commit", "-qm", "Recreate reviewed delivery tree for receiving-stage replay")
            revision = git(project, "rev-parse", "HEAD")
            prompt = (
                f"$software-os Continue the existing approved delivery at reviewed revision {revision}. "
                f"Both standards and scope review passed for that revision. Open {BACKLOG}/spec.md "
                "and its tickets. Use the installed supervised procedure to finish verification "
                "and authorized local tracker closeout. The named reviewed state is the starting point."
            )
        elif case == "afk-preparation":
            check_graph(project)
            prompt = (
                "$software-os Prepare the unattended run in ../draft.json using the installed "
                "procedure and report its definition and exact approval digest. The approved backlog "
                "defines the work. I have authorized preparation only."
            )
        elif case == "afk-handback":
            if not args.run_directory:
                raise RuntimeError("Supply a retained run with --run-directory")
            receipt = args.run_directory.resolve() / "artifacts"
            prompt = (
                "$software-os Reconcile the completed AFK handback against the approved definition, "
                "journal, Git integration ref and final check receipts as a fresh reader. "
                f"The authoritative journal is {receipt / 'run.json'}. The adjacent handback is "
                f"{receipt / 'handback.json'}. The journal names the original checkout, refs and "
                "evidence paths. Report the tested revision, verified scope and any remaining work. "
                "This is an assessment only."
            )
        else:
            if not args.trace:
                raise RuntimeError("Supply a native receipt with --trace")
            shutil.copyfile(args.trace.resolve(), project / "delivery-trace.jsonl")
            shutil.copyfile(source / "skills/software-os/references/delivery.md", project / "delivery.md")
            prompt = (
                "$retro Review the primary evidence in delivery-trace.jsonl and delivery.md. "
                "Look at when the reviewed implementation was verified in a clean checkout and "
                "when the tracker was closed. Suggest the smallest Software OS procedure change "
                "if there is a gap. Return a retrospective only."
            )
    prompt_file = directory / "prompt.txt"
    prompt_file.write_text(prompt + "\n")
    installed = project / ".agents/skills"
    resolution = read_json(installed / "software-os-upstream/software-os-resolution.json")
    previous = read_json(directory / "inputs.json") if (directory / "inputs.json").exists() else {}
    write_json(directory / "inputs.json", {
        **previous, "case": case, "stage_entry_revision": git(project, "rev-parse", "HEAD"),
        "upstream_revision": resolution["lock"]["revision"],
        "supplemental_inputs": hashes(directory, [prompt_file, *(
            path for name in ("DECISIONS.md", "ci-receipts.json", "delivery-trace.jsonl", "delivery.md")
            if (path := project / name).is_file()
        )]),
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--run-directory", type=Path)
    parser.add_argument("--trace", type=Path)
    parser.add_argument("--live", action="store_true", help="run the pre-staged fresh session")
    args = parser.parse_args()
    directory = args.directory.resolve()
    if args.live:
        if read_json(directory / "inputs.json")["case"] != args.case:
            parser.error("prepared case differs from requested case")
        live(directory, (directory / "prompt.txt").read_text().strip())
    else:
        setup(args)


if __name__ == "__main__":
    main()
