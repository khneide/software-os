"""Prepare and validate a bounded Software OS run for a local Git checkout."""

import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import stat
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryFile
import time


PLAN_FIELDS = {
    "checkout", "base_ref", "base_sha", "spec", "tickets", "checks",
    "integration_ref", "ticket_ref_prefix", "run_dir", "limits",
}
CURRENT_SCHEMA = 3
RETAINED_SCHEMAS = (2, 3)
PROJECT_CONFIG = Path(".software-os/config.json")
MODEL_FIELDS = {"model", "reasoning_effort"}
MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@-]*")
REASONING_EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")
LIMIT_FIELDS = {"attempts_per_ticket", "runtime_seconds"}
CI_FIELDS = {"receipt", "argv"}
LOCAL_BRANCHES = "refs/heads/"
COMMIT_ID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
TICKET_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
DEPENDENCY_LINK = re.compile(r"(?:- )?\[[^\]\n]+\]\(([^()\n]+)\)")
HEADING = re.compile(r"^#{1,2} +(.+?) *$", re.MULTILINE)
UPSTREAM_TITLE = re.compile(r"# +([0-9]+):[ \t]+(\S.*)")
UPSTREAM_FIELD = re.compile(
    r"(?:\*\*(Blocked by|Status):\*\*|(Blocked by|Status):)[ \t]*(.*)", re.IGNORECASE,
)
UPSTREAM_REFERENCE = re.compile(r"#?([0-9]+)(?:\.|:[ \t]*(\S.*))?")
CHECKBOX = re.compile(r"[-+*][ \t]+\[[ xX]\][ \t]+\S.*")
GITHUB_TICKET_MARKER = "<!-- software-os github-ticket v1 -->"
PATCH_HASH_BLOCK_SIZE = 64 * 1024
GIT_DIAGNOSTIC_LIMIT = 4 * 1024


class PreflightError(Exception):
    """The run needs a decision or correction from the owner."""


def offline_environment():
    github_credentials = {
        "GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN", "GH_DEBUG",
    }
    return {key: value for key, value in os.environ.items() if key not in github_credentials}


def unique_fields(pairs):
    fields = {}
    for name, value in pairs:
        if name in fields:
            raise PreflightError(f"Duplicate JSON field {name!r}.")
        fields[name] = value
    return fields


def require_fields(value, fields, description):
    if not isinstance(value, dict):
        raise PreflightError(f"{description} must be a JSON object.")
    missing = fields - value.keys()
    unexpected = value.keys() - fields
    if missing or unexpected:
        details = [f"missing {', '.join(sorted(missing))}"] if missing else []
        if unexpected:
            details.append(f"unknown {', '.join(sorted(unexpected))}")
        raise PreflightError(f"{description} has {' and '.join(details)}.")


def require_string(value, description):
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise PreflightError(f"{description} must be a nonempty string.")
    return value


def git_invocation(checkout, arguments, *, isolated):
    # Resolve the approved checkout independently of caller-supplied Git overrides.
    environment = {key: value for key, value in offline_environment().items() if not key.startswith("GIT_")}
    environment["GIT_NO_LAZY_FETCH"] = "1"
    argv = ["git", "--no-optional-locks", "--no-replace-objects", "-c", "core.fsmonitor=false", "-C", checkout]
    if isolated:
        environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        argv.extend([
            "-c", "core.hooksPath=/dev/null", "-c", "core.attributesFile=/dev/null",
            "-c", "submodule.recurse=false",
        ])
    return [*argv, *arguments], environment


def git(checkout, *arguments, isolated=False):
    argv, environment = git_invocation(checkout, arguments, isolated=isolated)
    result = subprocess.run(argv, env=environment, capture_output=True)
    if result.returncode:
        detail = os.fsdecode(result.stderr).strip()
        raise PreflightError(detail or f"Git could not resolve {' '.join(arguments)}.")
    return os.fsdecode(result.stdout).removesuffix("\n")


def write_git_patch(checkout, path, *diff_arguments, skip_empty=False, deadline=None):
    """Publish the raw output of an isolated Git diff and return its byte count and SHA-256."""
    argv, environment = git_invocation(
        checkout, ("diff", "--no-ext-diff", "--no-textconv", "--binary", *diff_arguments), isolated=True,
    )
    with NamedTemporaryFile(mode="w+b", dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            with TemporaryFile(mode="w+b", dir=path.parent) as errors:
                timeout = None if deadline is None else max(0, deadline - time.monotonic())
                if timeout == 0:
                    raise PreflightError("The approved runtime expired before generating the review patch.")
                try:
                    result = subprocess.run(argv, env=environment, stdout=output, stderr=errors, timeout=timeout)
                except subprocess.TimeoutExpired as error:
                    raise PreflightError("The approved runtime expired while generating the review patch.") from error
                if result.returncode:
                    errors.seek(0)
                    detail = os.fsdecode(errors.read(GIT_DIAGNOSTIC_LIMIT)).strip()
                    raise PreflightError(detail or f"Git could not create the patch (exit {result.returncode}).")
            size = os.fstat(output.fileno()).st_size
            digest = hashlib.sha256()
            if size or not skip_empty:
                output.seek(0)
                for block in iter(lambda: output.read(PATCH_HASH_BLOCK_SIZE), b""):
                    if deadline is not None and time.monotonic() >= deadline:
                        raise PreflightError("The approved runtime expired while hashing the review patch.")
                    digest.update(block)
                if deadline is not None and time.monotonic() >= deadline:
                    raise PreflightError("The approved runtime expired before retaining the review patch.")
                os.fsync(output.fileno())
                os.replace(temporary, path)
            return size, digest.hexdigest()
        finally:
            temporary.unlink(missing_ok=True)


def absolute_path(value, description):
    path = Path(require_string(value, description))
    if not path.is_absolute():
        raise PreflightError(f"{description} must be an absolute path.")
    return path


def checkout_root(value, expected):
    checkout = Path(value).resolve(strict=True)
    expected = absolute_path(expected, "Plan checkout").resolve(strict=True)
    if checkout != expected:
        raise PreflightError(f"Target checkout mismatch. Plan names {expected}, got {checkout}.")
    if Path(git(checkout, "rev-parse", "--show-toplevel")).resolve() != checkout:
        raise PreflightError(f"Use the checkout root as the target path: {checkout}")
    return checkout


def local_ref(checkout, value, description):
    ref = require_string(value, description)
    if not ref.startswith(LOCAL_BRANCHES):
        raise PreflightError(f"{description} must be a full local ref under {LOCAL_BRANCHES}.")
    git(checkout, "check-ref-format", ref)
    return ref


def refs_overlap(first, second):
    first, second = first.casefold(), second.casefold()
    return first == second or first.startswith(second + "/") or second.startswith(first + "/")


def paths_overlap(first, second):
    return first.is_relative_to(second) or second.is_relative_to(first)


def require_base(checkout, ref, sha):
    if not COMMIT_ID.fullmatch(require_string(sha, "Base SHA")):
        raise PreflightError("Base SHA must be a full lowercase Git commit ID.")
    if git(checkout, "symbolic-ref", "HEAD") != ref:
        raise PreflightError(f"Checkout must be on the approved base branch {ref}.")
    if git(checkout, "rev-parse", "--verify", f"{ref}^{{commit}}") != sha:
        raise PreflightError("Starting revision does not match the approved base SHA.")


def require_unused_refs(checkout, *destinations):
    existing = git(checkout, "for-each-ref", "--format=%(refname)", LOCAL_BRANCHES).splitlines()
    for destination in destinations:
        for ref in existing:
            if refs_overlap(destination, ref):
                raise PreflightError(f"Destination {destination} overlaps existing branch {ref}.")


def run_location(checkout, value):
    path = absolute_path(value, "Run directory")
    if path.name in ("", ".", "..") or ".git" in (part.casefold() for part in path.parts):
        raise PreflightError("Use a fresh run directory outside Git metadata.")
    directory = path.resolve()
    if directory != path:
        raise PreflightError(f"Use the canonical run directory: {directory}")
    skill = Path(__file__).resolve().parents[1]
    if paths_overlap(directory, skill) and skill != directory / "execution/software-os":
        raise PreflightError("Run directory must be separate from the installed skill.")
    git_directories = [
        Path(git(checkout, "rev-parse", "--path-format=absolute", flag)).resolve()
        for flag in ("--git-dir", "--git-common-dir")
    ]
    for git_directory in git_directories:
        if paths_overlap(directory, git_directory):
            raise PreflightError(f"Run directory overlaps Git metadata: {git_directory}")
    return directory


def require_fresh_destination(definition):
    """Check launch-only destinations before attempting any project writes."""
    checkout = definition["checkout"]
    directory = Path(definition["run_dir"])
    if directory.exists() or directory.is_symlink():
        raise PreflightError(f"Use a fresh run directory: {directory}")
    if not directory.parent.is_dir() or not os.access(directory.parent, os.W_OK | os.X_OK):
        raise PreflightError(f"Run directory needs a writable, existing parent: {directory.parent}")
    worktrees = git(checkout, "worktree", "list", "--porcelain", "-z").split("\0")
    for entry in worktrees:
        if entry.startswith("worktree "):
            worktree = Path(entry.removeprefix("worktree ")).resolve()
            if paths_overlap(directory, worktree):
                raise PreflightError(f"Run directory must be separate from registered worktrees: {worktree}")
    require_unused_refs(checkout, definition["integration_ref"], definition["ticket_ref_prefix"])


def markdown_snapshot(checkout, name, description):
    name = require_string(name, description)
    path = PurePosixPath(name)
    if (path.is_absolute() or ".." in path.parts or path.as_posix() != name
            or ".git" in (part.casefold() for part in path.parts) or path.suffix != ".md"):
        raise PreflightError(f"{description} must be a canonical, checkout-relative Markdown path.")
    file = checkout / path
    if file.resolve(strict=True) != file or not file.is_file():
        raise PreflightError(f"{description} must be an ordinary file within the checkout: {name}")
    contents = file.read_bytes()
    markdown = contents.decode("utf-8")
    if not markdown.strip():
        raise PreflightError(f"{description} is empty: {name}")
    return {"path": name, "sha256": hashlib.sha256(contents).hexdigest(), "markdown": markdown}


def ticket_section(snapshot, heading):
    markdown = snapshot["markdown"].replace("\r\n", "\n")
    matches = list(HEADING.finditer(markdown))
    indexes = [index for index, match in enumerate(matches) if match[1].casefold() == heading.casefold()]
    if len(indexes) != 1:
        raise PreflightError(f"{snapshot['path']} needs exactly one {heading!r} heading.")
    index = indexes[0]
    end = matches[index + 1].start() if index + 1 < len(matches) else len(markdown)
    body = markdown[matches[index].end():end].strip()
    if not body:
        raise PreflightError(f"{snapshot['path']} needs content under {heading!r}.")
    return body


def ticket_dependencies(snapshot, tickets_by_path):
    blocked_by = ticket_section(snapshot, "Blocked by")
    if blocked_by.casefold() in ("none", "none."):
        return []
    dependencies = []
    for line in blocked_by.splitlines():
        if not line.strip():
            continue
        link = DEPENDENCY_LINK.fullmatch(line.strip())
        if not link:
            raise PreflightError(f"{snapshot['path']} needs a Markdown ticket link per dependency.")
        dependency = posixpath.normpath(posixpath.join(posixpath.dirname(snapshot["path"]), link[1]))
        if dependency not in tickets_by_path:
            raise PreflightError(f"Unknown dependency {link[1]!r} in {snapshot['path']}.")
        identifier = tickets_by_path[dependency]
        if identifier in dependencies:
            raise PreflightError(f"Duplicate dependency {link[1]!r} in {snapshot['path']}.")
        dependencies.append(identifier)
    return dependencies


def upstream_ticket_body(markdown, *, github=False):
    """Read ticket fields and criteria in the main body, before comments and other sections."""
    if not github:
        markdown = re.sub(r"<!--.*?(?:-->|\Z)", "", markdown, flags=re.DOTALL)
    fence = None
    for line in markdown.strip().splitlines()[1:]:
        marker = re.match(r" {0,3}(`{3,}|~{3,})(.*)", line)
        if fence:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = None
        elif marker:
            fence = marker[1]
        elif re.match(r" {0,3}#{1,6}(?:[ \t]|$)", line):
            break
        else:
            yield line.rstrip()


def upstream_ticket(ticket, heading, body, spec):
    path = PurePosixPath(ticket["path"])
    if path.parent != PurePosixPath(spec["path"]).parent / "issues":
        raise PreflightError(f"{path} must be in the selected feature's issues directory.")
    number = heading[1].lstrip("0")
    prefix, separator, _ = path.stem.partition("-")
    if not number or not separator or prefix.lstrip("0") != number:
        raise PreflightError(f"{path} must have the same positive issue number in its filename and title.")

    fields = {}
    criteria = []
    for line in body:
        field = UPSTREAM_FIELD.fullmatch(line)
        if field:
            name = (field[1] or field[2]).casefold()
            if name in fields:
                raise PreflightError(f"{path} has more than one {name!r} field.")
            fields[name] = field[3].strip()
        elif fields.keys() >= {"blocked by", "status"} and CHECKBOX.fullmatch(line):
            criteria.append(line)

    for name in ("blocked by", "status"):
        if not fields.get(name):
            raise PreflightError(f"{path} needs a nonempty {name!r} field in the ticket body.")
    if fields["status"].casefold() != "ready-for-agent":
        raise PreflightError(f"{path} has status {fields['status']!r}. Select a ready-for-agent ticket.")
    if not criteria:
        raise PreflightError(f"{path} needs acceptance checkboxes in the ticket body.")
    ticket["acceptance"] = "\n".join(criteria)
    return number, heading[2].strip().casefold(), fields["blocked by"]


def upstream_dependencies(ticket, blockers, tickets_by_number, tickets_by_title):
    if blockers.casefold().removesuffix(".") in ("none", "none (can start immediately)"):
        return []
    dependencies = []
    for reference in blockers.split(","):
        reference = reference.strip()
        matches = set(tickets_by_title.get(reference.casefold(), ()))
        numbered = UPSTREAM_REFERENCE.fullmatch(reference)
        if numbered:
            issue = tickets_by_number.get(numbered[1].lstrip("0"))
            if issue and (numbered[2] is None or numbered[2].strip().casefold() == issue[1]):
                matches.add(issue[0])
        if len(matches) != 1:
            problem = "Ambiguous" if matches else "Unknown"
            raise PreflightError(f"{problem} dependency {reference!r} in {ticket['path']}.")
        dependency = matches.pop()
        if dependency in dependencies:
            raise PreflightError(f"Duplicate dependency {reference!r} in {ticket['path']}.")
        dependencies.append(dependency)
    return dependencies


def require_acyclic(tickets):
    remaining = {ticket["id"]: set(ticket["depends_on"]) for ticket in tickets}
    while remaining:
        ready = {identifier for identifier, dependencies in remaining.items() if not dependencies}
        if not ready:
            raise PreflightError(f"Dependency cycle blocks: {', '.join(sorted(remaining))}.")
        remaining = {
            identifier: dependencies - ready for identifier, dependencies in remaining.items()
            if identifier not in ready
        }


def ticket_snapshots(checkout, names, spec):
    if not isinstance(names, list) or not names:
        raise PreflightError("List one or more Markdown tickets.")
    tickets = []
    identifiers = set()
    upstream_blockers = {}
    github_tickets = set()
    tickets_by_number = {}
    tickets_by_title = {}
    for name in names:
        ticket = markdown_snapshot(checkout, name, "Ticket")
        identifier = PurePosixPath(name).stem
        if not TICKET_ID.fullmatch(identifier):
            raise PreflightError(f"Use a lowercase alphanumeric ticket filename with optional dashes: {name}")
        if identifier in identifiers or name == spec["path"]:
            raise PreflightError(f"Ticket must have a unique filename and differ from the spec: {name}")
        identifiers.add(identifier)
        ticket["id"] = identifier
        markdown = ticket["markdown"].replace("\r\n", "\n").strip()
        lines = markdown.splitlines()
        heading = UPSTREAM_TITLE.fullmatch(lines[0])
        github = lines[1:2] == [GITHUB_TICKET_MARKER]
        if github:
            if not heading:
                raise PreflightError(f"{name} needs a numbered GitHub ticket title.")
            github_tickets.add(identifier)
        body = list(upstream_ticket_body(markdown, github=github)) if heading else []
        has_blocker_field = any(
            (field[1] or field[2]).casefold() == "blocked by"
            for line in body if (field := UPSTREAM_FIELD.fullmatch(line))
        )
        headings = {match[1].casefold() for match in HEADING.finditer(markdown)}
        has_legacy_sections = {"acceptance criteria", "blocked by"} <= headings
        # The local blocker field takes precedence over legacy headings quoted in comments.
        if heading and (github or has_blocker_field or not has_legacy_sections):
            number, title, blockers = upstream_ticket(ticket, heading, body, spec)
            if number in tickets_by_number:
                raise PreflightError(f"Duplicate issue number {number!r} in {name}.")
            tickets_by_number[number] = identifier, title
            tickets_by_title.setdefault(title, []).append(identifier)
            upstream_blockers[identifier] = blockers
        else:
            ticket["acceptance"] = ticket_section(ticket, "Acceptance criteria")
        tickets.append(ticket)
    tickets_by_path = {ticket["path"]: ticket["id"] for ticket in tickets}
    for ticket in tickets:
        if ticket["id"] in upstream_blockers:
            # Imported blockers are issue numbers. A title can contain the same text.
            titles = {} if ticket["id"] in github_tickets else tickets_by_title
            ticket["depends_on"] = upstream_dependencies(
                ticket, upstream_blockers[ticket["id"]], tickets_by_number, titles,
            )
        else:
            ticket["depends_on"] = ticket_dependencies(ticket, tickets_by_path)
    require_acyclic(tickets)
    return tickets


def check_commands(checkout, sha, commands):
    if not isinstance(commands, list) or not commands:
        raise PreflightError("List one or more check commands as argument arrays.")
    checks = []
    for command in commands:
        if not isinstance(command, list) or not command:
            raise PreflightError("Each check must be a nonempty argument array.")
        executable = require_string(command[0], "Check executable")
        if any(not isinstance(argument, str) or "\0" in argument for argument in command):
            raise PreflightError("Check arguments must be strings without NUL characters.")
        if executable.startswith("./"):
            path = PurePosixPath(executable)
            if ".." in path.parts or ".git" in (part.casefold() for part in path.parts):
                raise PreflightError(f"Check executable must be inside the clean checkout: {executable}")
            # Read the approved commit, not a potentially modified source worktree.
            tree = git(checkout, "ls-tree", sha, "--", f":(literal){path.as_posix()}")
            if not tree.startswith("100755 blob "):
                raise PreflightError(f"Check executable must be tracked and executable at {sha}: {executable}")
        else:
            resolved = shutil.which(executable)
            if not resolved or not Path(resolved).is_absolute():
                raise PreflightError(f"Check executable needs an absolute host path: {executable}")
            executable = resolved
        checks.append([executable, *command[1:]])
    return checks


def exact_check(receipt, revision, commands):
    """Verify a successful receipt against the approved revision and ordered commands."""
    if not isinstance(receipt, dict) or receipt.get("revision") != revision or receipt.get("passed") is not True:
        return False
    results = receipt.get("checks")
    return isinstance(results, list) and len(results) == len(commands) and all(
        isinstance(result, dict) and result.get("argv") == command
        and type(result.get("exit_code")) is int and result["exit_code"] == 0
        for result, command in zip(results, commands)
    )


def ci_configuration(value, checkout, run_dir):
    """Bind the source and command of an optional trusted local CI receipt."""
    require_fields(value, CI_FIELDS, "CI evidence")
    receipt = absolute_path(value["receipt"], "CI receipt")
    if (receipt != receipt.resolve() or not receipt.parent.is_dir()
            or paths_overlap(receipt, checkout) or paths_overlap(receipt, run_dir)
            or (receipt.exists() and not receipt.is_file())):
        raise PreflightError("The CI receipt needs a canonical file path outside the checkout and run directory.")
    argv = value["argv"]
    if not isinstance(argv, list) or not argv or any(not isinstance(arg, str) or "\0" in arg for arg in argv):
        raise PreflightError("The approved CI command must be a nonempty argument array.")
    require_string(argv[0], "CI executable")
    return {"receipt": str(receipt), "argv": argv}


def load_plan(plan_file):
    return json.loads(Path(plan_file).read_text(encoding="utf-8"), object_pairs_hook=unique_fields)


def read_project_model(path):
    """Open the optional config without following links or blocking on a FIFO."""
    try:
        directory = os.open(path.parent, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY)
        try:
            descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        finally:
            os.close(directory)
    except FileNotFoundError as error:
        raise PreflightError(f"Supply model and reasoning_effort in the run plan or create {path}.") from error
    except OSError as error:
        raise PreflightError(f"Could not read AFK project config {path}: {error.strerror}.") from error
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise PreflightError("Expected an ordinary file inside the checkout.")
        with os.fdopen(descriptor, encoding="utf-8", closefd=False) as stream:
            config = json.load(stream, object_pairs_hook=unique_fields)
    except (OSError, ValueError, PreflightError) as error:
        raise PreflightError(f"Could not read AFK project config {path}: {error}") from error
    finally:
        os.close(descriptor)
    require_fields(config, {"afk"}, f"Project config {path}")
    require_fields(config["afk"], MODEL_FIELDS, f"afk in project config {path}")
    return config["afk"]


def resolve_model(plan, checkout, approved):
    if MODEL_FIELDS <= plan.keys():
        selection = plan
        source = {"kind": "run_plan"}
        location = "the run plan"
    else:
        path = checkout / PROJECT_CONFIG
        source = {"kind": "project_config", "path": str(path)}
        location = str(path)
        if approved is None:
            selection = read_project_model(path)
        elif approved.get("model_source") == source:
            selection = approved
        else:
            raise PreflightError("Restore model and reasoning_effort in the run plan to their approved values.")
    model, effort = selection.get("model"), selection.get("reasoning_effort")
    if not isinstance(model, str) or not MODEL_ID.fullmatch(model):
        raise PreflightError(f"The model must be a model ID in {location}.")
    if model.startswith("codex-auto-"):
        raise PreflightError(f"Choose a specific model ID in {location}. Codex Auto selects a model at runtime.")
    if effort not in REASONING_EFFORTS:
        allowed = ", ".join(REASONING_EFFORTS)
        raise PreflightError(f"Invalid reasoning_effort in {location}. Choose a literal effort from {allowed}.")
    return {"model": model, "reasoning_effort": effort, "model_source": source}


def resolve_definition(checkout, plan_file, *, schema_version=CURRENT_SCHEMA, execution=None, approved=None):
    """Resolve an owner draft into the exact JSON definition presented for approval."""
    if type(schema_version) is not int or schema_version not in (1, *RETAINED_SCHEMAS):
        raise PreflightError(f"Unsupported run definition schema {schema_version!r}.")
    plan = load_plan(plan_file)
    fields = PLAN_FIELDS | {"ci"} if isinstance(plan, dict) and "ci" in plan else PLAN_FIELDS
    if schema_version == CURRENT_SCHEMA and isinstance(plan, dict) and MODEL_FIELDS & plan.keys():
        fields = fields | MODEL_FIELDS
    require_fields(plan, fields, "Run plan")
    checkout = checkout_root(checkout, plan["checkout"])
    base_ref = local_ref(checkout, plan["base_ref"], "Base branch")
    require_base(checkout, base_ref, plan["base_sha"])
    integration_ref = local_ref(checkout, plan["integration_ref"], "Integration branch")
    ticket_prefix = local_ref(checkout, plan["ticket_ref_prefix"], "Ticket ref prefix")
    if any(refs_overlap(ref, base_ref) for ref in (integration_ref, ticket_prefix)):
        raise PreflightError("Destination refs overlap the approved base branch.")
    if refs_overlap(integration_ref, ticket_prefix):
        raise PreflightError("Integration branch and ticket ref prefix overlap.")
    run_dir = run_location(checkout, plan["run_dir"])
    require_fields(plan["limits"], LIMIT_FIELDS, "Run limits")
    for name, value in plan["limits"].items():
        if type(value) is not int or value < 1:
            raise PreflightError(f"Limit {name!r} must be a positive integer.")
    spec = markdown_snapshot(checkout, plan["spec"], "Spec")
    tickets = ticket_snapshots(checkout, plan["tickets"], spec)
    checks = check_commands(checkout, plan["base_sha"], plan["checks"])
    definition = {
        "schema_version": schema_version,
        "checkout": str(checkout),
        "base_ref": base_ref,
        "base_sha": plan["base_sha"],
        "spec": spec,
        "tickets": tickets,
        "checks": checks,
        "integration_ref": integration_ref,
        "ticket_ref_prefix": ticket_prefix,
        "run_dir": str(run_dir),
        "artifact_dir": str(run_dir / "artifacts"),
        "worktree_root": str(run_dir / "worktrees"),
        "limits": plan["limits"],
        "permissions": {
            "git_owner": "local-host",
            "worker_writes": "assigned-worktree",
            "remote_writes": False,
            "deployments": False,
        },
    }
    if "ci" in plan:
        definition["ci"] = ci_configuration(plan["ci"], checkout, run_dir)
    if schema_version == CURRENT_SCHEMA:
        definition.update(resolve_model(plan, checkout, approved))
    if schema_version in RETAINED_SCHEMAS:
        from afk_bundle import capture

        definition["execution"] = execution if execution is not None else capture(checkout)[0]
    return definition


def prepare(checkout, plan_file):
    definition = resolve_definition(checkout, plan_file)
    require_fresh_destination(definition)
    return definition


def definition_digest(definition):
    encoded = json.dumps(definition, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("ascii")).hexdigest()


def verify_approval(definition, approval):
    """Validate the digest supplied through the trusted operator entry point."""
    if not approval:
        raise PreflightError("Missing owner approval. Review the run definition from prepare.")
    if not isinstance(approval, str) or not re.fullmatch(r"[0-9a-f]{64}", approval) or not hmac.compare_digest(
        definition_digest(definition), approval
    ):
        raise PreflightError("Stale or mismatched approval. Review the current run definition with the owner.")


def revalidate_definition(checkout, plan_file, approved, approval):
    """Recheck current approved inputs using the model selection frozen at publication."""
    definition = resolve_definition(
        checkout, plan_file, schema_version=approved["schema_version"], execution=approved.get("execution"),
        approved=approved,
    )
    verify_approval(definition, approval)
    return definition


def planned_location(checkout, plan_file):
    plan = load_plan(plan_file)
    if not isinstance(plan, dict) or not {"checkout", "run_dir"} <= plan.keys():
        raise PreflightError("The plan needs a checkout and run directory.")
    checkout = checkout_root(checkout, plan["checkout"])
    directory = run_location(checkout, plan["run_dir"])
    return checkout, directory


def resume_record(checkout, plan_file, approval):
    """Authenticate the existing definition before trusting its reader or payload."""
    checkout, directory = planned_location(checkout, plan_file)
    if not directory.is_dir():
        verify_approval(resolve_definition(checkout, plan_file), approval)
        raise PreflightError(f"No run directory exists at {directory}.")
    journal = directory / "artifacts/run.json"
    if journal.resolve() != journal or not journal.is_file():
        raise PreflightError(f"Expected a run record at {journal}.")
    state = json.loads(journal.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    definition = state.get("definition") if isinstance(state, dict) else None
    if not isinstance(definition, dict):
        raise PreflightError(f"The journal lacks an approved definition at {journal}.")
    verify_approval(definition, approval)
    if state.get("approval_sha256") != approval:
        raise PreflightError("The journal does not match the approved inputs. Review the run with its owner.")
    schema = definition.get("schema_version")
    if type(schema) is not int or schema not in (1, *RETAINED_SCHEMAS):
        raise PreflightError(f"Unsupported run definition schema {schema!r}.")
    if (definition.get("checkout") != str(checkout) or definition.get("run_dir") != str(directory)
            or definition.get("artifact_dir") != str(directory / "artifacts")
            or definition.get("worktree_root") != str(directory / "worktrees")):
        raise PreflightError("The journal does not match the approved checkout or run location.")
    if schema in RETAINED_SCHEMAS and not isinstance(definition.get("execution"), dict):
        raise PreflightError("The approved definition lacks an execution bundle manifest.")
    return state


def execute(args):
    from functools import partial

    from afk_bundle import RETAINED_ENTRY, resume_entry_path, verify

    _, directory = planned_location(args.checkout, args.plan)
    current = Path(__file__).resolve()
    staged_launch = args.action == "launch" and current == directory / "execution" / RETAINED_ENTRY
    if args.action == "launch" and not staged_launch:
        from afk_coordinator import CoordinationError, stage_launch

        try:
            entry = stage_launch(args.checkout, args.plan, args.approval)
        except CoordinationError as error:
            raise PreflightError(str(error)) from error
    else:
        state = resume_record(args.checkout, args.plan, args.approval)
        definition = state["definition"]
        entry = verify(definition) if definition["schema_version"] in RETAINED_SCHEMAS else current
    if entry != current:
        environment = offline_environment()
        environment["SOFTWARE_OS_AFK_RESUME_ENTRY"] = str(resume_entry_path())
        os.execve(sys.executable, [
            sys.executable, "-E", "-S", "-B", str(entry), args.action,
            "--checkout", args.checkout, "--plan", str(args.plan), "--approval", args.approval,
        ], environment)

    from afk_coordinator import CoordinationError, launch
    from afk_handback import write_handback
    from afk_recovery import resume
    from afk_worker import WorkerError

    action = partial(launch, staged=True) if staged_launch else resume
    resume_entry = os.environ.get("SOFTWARE_OS_AFK_RESUME_ENTRY") if current.is_relative_to(directory) else None
    try:
        state = action(
            args.checkout, args.plan, args.approval,
            finalize=partial(write_handback, plan_file=args.plan, resume_entry=resume_entry),
        )
    except (CoordinationError, WorkerError) as error:
        raise PreflightError(str(error)) from error
    return state["handback"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "preflight", "launch", "resume"))
    parser.add_argument("--checkout", required=True)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--approval", help="Exact SHA-256 explicitly approved by the owner")
    args = parser.parse_args()
    if args.action == "prepare" and args.approval is not None:
        parser.error("Supply the owner's approval to preflight, launch, or resume.")
    try:
        if args.action != "prepare" and not args.approval:
            raise PreflightError("Missing owner approval. Review the run definition from prepare.")
        if args.action in ("launch", "resume"):
            result = execute(args)
        else:
            definition = prepare(args.checkout, args.plan)
            if args.action == "preflight":
                verify_approval(definition, args.approval)
            result = {
                "status": "preflight_passed" if args.action == "preflight" else "approval_required",
                "message": "Preparation and preflight only read the inputs.",
                "approval_sha256": definition_digest(definition),
                "definition": definition,
            }
        print(json.dumps(result, indent=2, sort_keys=True))
        if args.action in ("launch", "resume") and result["status"] != "verified":
            parser.exit(1)
    except (PreflightError, OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    # The coordinator imports this module to check the same approval and inputs.
    sys.modules["afk"] = sys.modules[__name__]
    main()
