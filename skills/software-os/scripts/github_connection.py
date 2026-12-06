"""Select a GitHub.com credential for one Software OS tracker operation."""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass, field
import getpass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import warnings


HOST = "github.com"
TOKEN_STORE_SERVICE = "software-os-github.com"
TOKEN_VARIABLES = ("GH_TOKEN", "GITHUB_TOKEN")
LOGIN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}")
NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}")
REPOSITORY = re.compile(r"(?:github\.com/)?([a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+)", re.IGNORECASE)
TOKEN = re.compile(r"[a-zA-Z0-9_.~-]{1,1024}")
REMOVE_FROM_CHILD = (
    *TOKEN_VARIABLES, "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN", "GH_REPO",
    "GH_DEBUG", "DEBUG", "GH_PAGER", "PAGER", "GH_FORCE_TTY",
)
SETUP = (
    "Run gh auth login --hostname github.com --web in your terminal, "
    "or select a private terminal token with --connection prompt."
)


class ConnectionError(Exception):
    """The selected GitHub connection could not be used."""


def normalize_repository(repository):
    match = REPOSITORY.fullmatch(repository) if isinstance(repository, str) else None
    if not match or match[1].split("/")[1] in {".", ".."}:
        raise ConnectionError("Use an explicit GitHub.com repository in OWNER/REPO form.")
    return match[1].lower()


def _reference(value):
    if value == "prompt":
        return "prompt", ""
    if isinstance(value, str):
        method, _, name = value.partition(":")
        if method == "cli" and LOGIN.fullmatch(name):
            return method, name
        if method == "token" and NAME.fullmatch(name):
            return method, name.lower()
        if method == "env" and name in TOKEN_VARIABLES:
            return method, name
    raise ConnectionError("Use a connection reference of cli:LOGIN, token:NAME, env:GH_TOKEN, "
                          "env:GITHUB_TOKEN or prompt.")


def _config_dir():
    path = Path(os.environ.get("SOFTWARE_OS_GITHUB_CONFIG_DIR") or
                Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "software-os")
    if not path.is_absolute():
        raise ConnectionError("The Software OS GitHub preferences directory must be an absolute path.")
    return path


def _load(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"repositories": {}, "tokens": {}}
    except (OSError, ValueError):
        raise ConnectionError("Could not read the user-local Software OS GitHub preferences.") from None
    if not (isinstance(data, dict) and data.keys() == {"repositories", "tokens"}
            and all(isinstance(value, dict) for value in data.values())):
        raise ConnectionError("The user-local Software OS GitHub preferences are invalid.")
    return data


def _preferences():
    return _load(_config_dir() / "github-connections.json")


def _login(value):
    return value if isinstance(value, str) and LOGIN.fullmatch(value) else None


def _preferred(data, repository):
    record = data["repositories"].get(f"{HOST}/{repository}")
    if record is None:
        return None
    if (not isinstance(record, dict) or record.keys() != {"reference", "login", "method"}
            or not _login(record["login"])):
        raise ConnectionError(f"The remembered GitHub connection for {repository} is invalid.")
    method, name = _reference(record["reference"])
    if method not in {"cli", "token"} or method != record["method"] or (
            method == "cli" and name.lower() != record["login"].lower()):
        raise ConnectionError(f"The remembered GitHub connection for {repository} is invalid.")
    return record


def _token_login(data, name):
    if name not in data["tokens"]:
        raise ConnectionError(f"Unknown token connection token:{name}. Use list to see connections "
                              "or token-add to register it through a private terminal.")
    login = _login(data["tokens"][name])
    if login is None:
        raise ConnectionError(f"The registration for token:{name} is invalid.")
    return login


@contextmanager
def _update_preferences():
    # The lock protects updates from different projects using the same preferences.
    try:
        import fcntl
    except ImportError:
        raise ConnectionError("This platform cannot remember GitHub connections. "
                              "Choose a connection for each operation.") from None
    directory = _config_dir()
    path = directory / "github-connections.json"
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(directory / "github-connections.lock", os.O_CREAT | os.O_RDWR, 0o600)
        with os.fdopen(fd, "r+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            data = _load(path)
            yield data
            fd, temporary = tempfile.mkstemp(dir=directory, prefix="github-connections.")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as out:
                    json.dump(data, out, indent=2, sort_keys=True)
                    out.write("\n")
                os.replace(temporary, path)
            finally:
                Path(temporary).unlink(missing_ok=True)
    except OSError:
        raise ConnectionError("Could not save the user-local Software OS GitHub preferences.") from None


def _environment():
    environment = {key: value for key, value in os.environ.items() if key not in REMOVE_FROM_CHILD}
    environment.update(GH_HOST=HOST, GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1",
                       GH_NO_EXTENSION_UPDATE_NOTIFIER="1")
    return environment


def _process(command, *, environment, timeout=60, input=None, cwd=None):
    stream = {"stdin": subprocess.DEVNULL} if input is None else {"input": input}
    return subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace",
                          env=environment, timeout=timeout, cwd=cwd, **stream)


def _gh(args, *, token=None, timeout=60, input=None, cwd=None):
    environment = _environment()
    if token:
        environment["GH_TOKEN"] = token
    try:
        return _process(["gh", *args], environment=environment, timeout=timeout, input=input, cwd=cwd)
    except FileNotFoundError:
        raise ConnectionError("GitHub CLI (gh) is missing. Install it from https://cli.github.com/ "
                              "and verify gh --version.") from None


def _discover_cli():
    args = ["auth", "status", "--hostname", HOST, "--json", "hosts"]
    try:
        result = _gh([*args, "--no-refresh"])
        if result.returncode and "unknown flag: --no-refresh" in result.stderr:
            result = _gh(args)
    except (OSError, subprocess.TimeoutExpired):
        raise ConnectionError("Could not list saved GitHub CLI logins. "
                              "Use --connection cli:LOGIN or check GitHub connectivity.") from None
    if result.returncode:
        raise ConnectionError("Could not list saved GitHub CLI logins. Upgrade gh or choose "
                              "--connection cli:LOGIN explicitly.")
    try:
        accounts = json.loads(result.stdout)["hosts"].get(HOST, [])
    except (ValueError, KeyError, AttributeError, TypeError):
        raise ConnectionError("GitHub CLI returned an invalid account list. "
                              "Use --connection cli:LOGIN explicitly.") from None
    if not isinstance(accounts, list):
        raise ConnectionError("GitHub CLI returned an invalid account list.")
    unique = {}
    for account in accounts:
        login = _login(account.get("login")) if isinstance(account, dict) else None
        if login:
            unique[login.lower()] = {
                "reference": f"cli:{login}", "method": "cli", "login": login,
                "active": account.get("active") is True, "usable": account.get("state") == "success",
            }
    return sorted(unique.values(), key=lambda entry: entry["reference"])


def _saved_connections(data):
    tokens = [{"reference": f"token:{name}", "method": "token", "login": _token_login(data, name)}
              for name in sorted(data["tokens"]) if NAME.fullmatch(name)]
    return [*_discover_cli(), *tokens]


def _cli_token(name, repository):
    try:
        result = _gh(["auth", "token", "--hostname", HOST, "--user", name])
    except (OSError, subprocess.TimeoutExpired):
        raise ConnectionError(f"Could not retrieve CLI login {name} for {repository}. {SETUP}") from None
    token = result.stdout.strip()
    if result.returncode or not TOKEN.fullmatch(token):
        raise ConnectionError(f"Could not retrieve CLI login {name} for {repository}. {SETUP}")
    return token


def _prompt_token():
    # GetPassWarning is raised before getpass falls back to echoing input.
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            token = getpass.getpass("GitHub personal access token (hidden): ").strip()
    except (getpass.GetPassWarning, EOFError, OSError, KeyboardInterrupt):
        raise ConnectionError("Open a private local terminal to enter the GitHub token, "
                              "or supply an existing GH_TOKEN or GITHUB_TOKEN.") from None
    if not TOKEN.fullmatch(token):
        raise ConnectionError("Enter a valid GitHub personal access token in the private terminal.")
    return token


def _keychain(name, token=None):
    action = "store" if token is not None else "retrieve"
    incoming = None
    if sys.platform == "darwin" and shutil.which("security"):
        arguments = ["-a", name, "-s", TOKEN_STORE_SERVICE]
        if token is None:
            command = ["security", "find-generic-password", *arguments, "-w"]
        else:
            # security's command interpreter reads the secret on its input pipe.
            # Name and token are validated single words, and no token is placed in argv.
            command = ["security", "-i"]
            incoming = " ".join(["add-generic-password", "-U", *arguments, "-w", token]) + "\n"
    elif sys.platform.startswith("linux") and shutil.which("secret-tool"):
        arguments = ["service", TOKEN_STORE_SERVICE, "account", name]
        if token is None:
            command = ["secret-tool", "lookup", *arguments]
        else:
            command = ["secret-tool", "store", "--label=Software OS GitHub connection", *arguments]
            incoming = token
    else:
        raise ConnectionError("The OS credential store is unavailable. Use --connection prompt "
                              "for private, session-only GitHub access.")
    try:
        result = _process(command, environment=_environment(), input=incoming)
    except (OSError, subprocess.TimeoutExpired):
        result = None
    secret = result.stdout.strip() if result is not None else ""
    if result is not None and result.returncode == 0:
        if token is None and TOKEN.fullmatch(secret):
            return secret
        if token is not None and (command[0] != "security" or _keychain(name) == token):
            return None
    raise ConnectionError(f"Could not {action} token:{name} in the OS credential store. "
                          "Unlock the store or use --connection prompt for this operation.")


@dataclass(frozen=True)
class Operation:
    repository: str
    login: str
    method: str
    reference: str
    _token: str = field(repr=False, compare=False)

    def _secrets(self):
        return {self._token, *(os.environ.get(key) for key in TOKEN_VARIABLES)} - {None, ""}

    def require_credential_free(self, data):
        if any(secret in data for secret in self._secrets()):
            raise ConnectionError("The tracker operation contains GitHub credential material in its data.")

    def run(self, args, *, timeout=60, input=None, cwd=None):
        """Run a GitHub.com API call with only this operation's credential."""
        prefix = ["api", "--hostname", HOST, "--method"]
        if len(args) < 6 or list(args[:4]) != prefix:
            raise ConnectionError("The tracker operation must use an explicit GitHub.com API call.")
        method, endpoint, *options = args[4:]
        path = endpoint.partition("?")[0].lower()
        root = f"repos/{self.repository}"
        if not (path == root or path.startswith(root + "/") or (endpoint == "user" and method == "GET")):
            raise ConnectionError(f"The tracker operation must stay within {HOST}/{self.repository}.")
        if not ((method == "GET" and options in ([], ["--paginate", "--slurp"]) and input is None)
                or (method == "POST" and options == ["--input", "-"] and input is not None)):
            raise ConnectionError("The tracker operation used unsupported GitHub API arguments.")
        if input is not None:
            self.require_credential_free(input)
        try:
            result = _gh(args, token=self._token, timeout=timeout, input=input, cwd=cwd)
        except subprocess.TimeoutExpired as error:
            raise subprocess.TimeoutExpired(error.cmd, error.timeout) from None
        secrets = self._secrets()
        if any(secret in result.stdout for secret in secrets):
            raise ConnectionError("GitHub CLI returned credential material where tracker data was expected.")
        for secret in sorted(secrets, key=len, reverse=True):
            result.stderr = result.stderr.replace(secret, "[redacted]")
        return result

    def metadata(self):
        return {"login": self.login, "method": self.method, "reference": self.reference}

    def require_rememberable(self):
        if self.method not in {"cli", "token"}:
            raise ConnectionError("Session credentials cannot be remembered. "
                                  "Use a named CLI login or register a token with token-add.")

    def remember(self):
        self.require_rememberable()
        with _update_preferences() as data:
            data["repositories"][f"{HOST}/{self.repository}"] = self.metadata()


def _identify(repository, method, reference, token, expected_login=None):
    try:
        result = Operation(repository, "", method, reference, token).run(
            ["api", "--hostname", HOST, "--method", "GET", "user"]
        )
    except (OSError, subprocess.TimeoutExpired):
        raise ConnectionError(f"Could not verify {reference} for {repository}. "
                              "Check GitHub connectivity and retry.") from None
    login = None
    if result.returncode == 0:
        try:
            login = _login(json.loads(result.stdout)["login"])
        except (ValueError, KeyError, TypeError):
            pass
    if not login:
        if method == "env":
            help_text = "Replace or unset that variable in your terminal and retry with your chosen connection."
        elif method == "cli":
            help_text = SETUP
        else:
            help_text = "Check its expiration or select a different connection and retry."
        raise ConnectionError(f"GitHub could not verify {reference} for {repository}. {help_text}")
    if expected_login and login.lower() != expected_login.lower():
        raise ConnectionError(f"GitHub verified {reference} as {login} for {repository}, but the "
                              f"connection belongs to {expected_login}. Correct the connection and retry.")
    if method == "cli":
        reference = f"cli:{login}"
    return Operation(repository, login, method, reference, token)


def _inherited():
    return next(((key, os.environ[key]) for key in TOKEN_VARIABLES if os.environ.get(key)), (None, None))


def resolve(repository, connection=None, *, remember=False, ignore_environment=False):
    """Resolve and verify identity before the caller starts any repository request."""
    repository = normalize_repository(repository)
    data = _preferences() if connection is None else None
    preferred = _preferred(data, repository) if data is not None else None
    environment_name, environment_token = (None, None) if ignore_environment else _inherited()
    if preferred:
        connection = preferred["reference"]
    if connection is None and environment_name:
        connection = f"env:{environment_name}"
    if connection is None:
        options = _saved_connections(data)
        usable = [entry for entry in options if entry.get("usable", True)]
        if len(usable) == 1:
            connection = usable[0]["reference"]
        elif options:
            references = ", ".join(entry["reference"] for entry in options)
            raise ConnectionError(f"Choose a GitHub connection for {repository} with --connection: "
                                  f"{references}. {SETUP}")
        else:
            raise ConnectionError(f"No GitHub connection is set up for {repository}. {SETUP}")

    method, name = _reference(connection)
    reference = f"{method}:{name}" if name else "prompt"
    expected_login = preferred["login"] if preferred else None
    if method == "cli":
        token = _cli_token(name, repository)
        expected_login = name
    elif method == "token":
        expected_login = _token_login(data if data is not None else _preferences(), name)
        token = _keychain(name)
    elif method == "env":
        if ignore_environment:
            raise ConnectionError("Choose an environment connection or --ignore-environment.")
        token = os.environ.get(name, "")
        if not TOKEN.fullmatch(token):
            raise ConnectionError(f"Set a valid {name} in your terminal and retry {repository}, "
                                  "or select a different connection.")
    else:
        token = _prompt_token()
    if method != "env" and environment_name and environment_token != token:
        raise ConnectionError(f"Inherited {environment_name} conflicts with {reference} for {repository}. "
                              f"Choose --connection env:{environment_name} to use it, or unset it or "
                              "pass --ignore-environment to use the selected connection.")
    operation = _identify(repository, method, reference, token, expected_login)
    if remember:
        operation.remember()
    return operation


def add_selection_arguments(parser):
    parser.add_argument("--connection", help="cli:LOGIN, token:NAME, env:GH_TOKEN, env:GITHUB_TOKEN or prompt")
    parser.add_argument("--remember-connection", action="store_true", help="save the selection for this repository")
    parser.add_argument("--ignore-environment", action="store_true", help="ignore inherited GitHub token variables")


def _verify_read(operation, issue):
    print(f"GitHub repository {HOST}/{operation.repository}, verified login {operation.login} "
          f"({operation.reference}). Checking Issues read access.", file=sys.stderr, flush=True)
    suffix = f"/{issue}" if issue is not None else "?per_page=1"
    endpoint = f"repos/{operation.repository}/issues{suffix}"
    try:
        result = operation.run(["api", "--hostname", HOST, "--method", "GET", endpoint])
    except (OSError, subprocess.TimeoutExpired):
        raise ConnectionError(f"Could not check Issues read access for {operation.repository}. "
                              "Check GitHub connectivity and retry.") from None
    if result.returncode:
        raise ConnectionError(f"GitHub denied or could not read {endpoint} for {operation.login}. "
                              f"Verify the target and grant Issues read access to {operation.repository}.")
    try:
        data = json.loads(result.stdout)
    except ValueError:
        data = None
    if issue is not None and isinstance(data, dict) and "pull_request" in data:
        raise ConnectionError(f"GitHub returned a pull request for {operation.repository}#{issue}.")
    if not (isinstance(data, list) if issue is None else
            isinstance(data, dict) and data.get("number") == issue):
        raise ConnectionError(f"GitHub did not return the requested Issues data for {operation.repository}.")


def _add_token(args):
    if not NAME.fullmatch(args.name):
        raise ConnectionError("Use a token connection name with letters, numbers, dots, hyphens or underscores.")
    name = args.name.lower()
    repository = normalize_repository(args.repo)
    token = _prompt_token()
    environment_name, environment_token = (None, None) if args.ignore_environment else _inherited()
    if environment_name and environment_token != token:
        raise ConnectionError(f"Inherited {environment_name} conflicts with token:{name} for {repository}. "
                              "Unset it or pass --ignore-environment to register the privately entered token.")
    operation = _identify(repository, "token", f"token:{name}", token)
    _verify_read(operation, args.issue)
    with _update_preferences() as data:
        previous = data["tokens"].get(name)
        if previous is not None and _token_login(data, name).lower() != operation.login.lower():
            raise ConnectionError(f"token:{name} already serves a different GitHub login. Choose another name.")
        _keychain(name, token)
        data["tokens"][name] = operation.login
        if args.remember_connection:
            data["repositories"][f"{HOST}/{repository}"] = operation.metadata()
    return operation


def _issue_number(value):
    try:
        number = int(value)
    except ValueError:
        number = 0
    if number < 1:
        raise argparse.ArgumentTypeError("use a positive issue number")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("list", help="show saved CLI logins, named tokens and inherited token sources")
    status = sub.add_parser("status", help="show the remembered repository selection")
    status.add_argument("--repo", required=True)
    for action in ("verify", "prefer", "token-add"):
        command = sub.add_parser(action)
        command.add_argument("--repo", required=True)
        command.add_argument("--issue", type=_issue_number, help="verify access to a specific issue")
        if action == "token-add":
            command.add_argument("--name", required=True)
            command.add_argument("--remember-connection", action="store_true")
            command.add_argument("--ignore-environment", action="store_true")
        else:
            add_selection_arguments(command)
    args = parser.parse_args()
    try:
        if args.action == "list":
            result = {"connections": _saved_connections(_preferences()),
                      "environment": [key for key in TOKEN_VARIABLES if os.environ.get(key)]}
        elif args.action == "status":
            repository = normalize_repository(args.repo)
            result = {"repository": repository, "preferred": _preferred(_preferences(), repository)}
        else:
            if args.action == "token-add":
                operation = _add_token(args)
            else:
                if args.action == "prefer" and not args.connection:
                    raise ConnectionError("Specify the connection to remember with --connection.")
                operation = resolve(args.repo, args.connection, ignore_environment=args.ignore_environment)
                remember = args.action == "prefer" or args.remember_connection
                if remember:
                    operation.require_rememberable()
                _verify_read(operation, args.issue)
                if remember:
                    operation.remember()
            result = {"repository": operation.repository, "connection": operation.metadata(), "issues_read": True}
    except ConnectionError as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
