# GitHub connections

Use this procedure for a live GitHub issue import or for GitHub planning reads and publication through Software OS. For AFK, take the source repository from the requested issue URL. For publication, use the explicit GitHub.com `OWNER/REPO` from the project's tracker configuration. Confirm an ambiguous destination with the owner, including in a fork. Keep the original issue selection or planning request in the conversation so you can continue after setup.

## Inspect or change a remembered connection

Resolve `skill_dir` to the absolute path of the installed Software OS skill and `repo` to the requested `OWNER/REPO`. Use `status` to inspect the remembered choice offline. On an explicit request to change it, set `connection` to the selected `cli:LOGIN` or `token:NAME` reference and run `prefer`. This checks Issues read access for the repository before saving. Use the repository-level check for a preference change without a particular issue.

```sh
python3 "$skill_dir/scripts/github_connection.py" status --repo "$repo"
python3 "$skill_dir/scripts/github_connection.py" prefer --repo "$repo" --connection "$connection"
```

## Check the local connection

Resolve `skill_dir` to the absolute path of the installed Software OS skill and `repo` to `OWNER/REPO`. For live tracker work, run `command -v gh` on the local host. If it is missing, identify the platform and show the exact install command, such as `brew install gh` on a Mac with Homebrew. Ask permission before running it. After an approved install, verify `gh --version`. If the owner declines, stop the GitHub operation.

Inspect the remembered choice for the requested repository. If the owner wants to see their options or a choice is needed, list available connection references and inherited token variable names.

```sh
python3 "$skill_dir/scripts/github_connection.py" status --repo "$repo"
python3 "$skill_dir/scripts/github_connection.py" list
```

Use the remembered connection or the owner's explicit choice. Without a preference, a supplied `GH_TOKEN` or `GITHUB_TOKEN` is eligible, with `GH_TOKEN` taking precedence. Otherwise, proceed with a single available connection. Offer the saved `cli:LOGIN` and `token:NAME` references when there is a choice, along with the setup options below. Use the login spelling returned by `list`. For a one-time override, pass `--connection REF`. For future use from any clone, add `--remember-connection` with a named CLI or token connection, or run `prefer` as shown below. Reusing a connection for a different repo requires access to that repo.

## Connect with GitHub CLI

Give the owner this command to run in their local terminal, from any directory. It ignores inherited GitHub token variables for the command.

```sh
env -u GH_TOKEN -u GITHUB_TOKEN -u GH_ENTERPRISE_TOKEN -u GITHUB_ENTERPRISE_TOKEN \
  gh auth login --hostname github.com --web
```

The Git protocol prompt sets the CLI's host-wide preference for Git operations. For issue-only setup, suggest HTTPS if the owner has no established preference. If asked to authenticate Git with these credentials, choose **No** to skip configuring the Git credential helper. The owner enters any device code in the browser and checks that GitHub shows the intended login before authorizing the CLI. Review the access on that screen. CLI OAuth can allow access across repositories the account can reach. Offer the fine-grained token route when the owner wants to limit access to selected repositories. [GitHub CLI login](https://cli.github.com/manual/gh_auth_login)

After browser consent, run `list` again to find the new login, then select it and verify access. GitHub issue operations use the named CLI login directly. A later import or publication does not switch the active CLI account.

## Connect with a personal access token

Offer an existing token suitable for the requested repository, or guide the owner through GitHub's fine-grained token form. Have the owner confirm the browser login, name the token, set an expiration, choose the resource owner, then choose **Only select repositories** and select the requested repository or repositories for that owner. Under **Repository permissions**, set **Issues** to **Read-only** for imports and planning reads. Select **Read and write** when the owner wants the token to support authorized spec or ticket publication. If organization approval is required, wait for access to be granted before retrying. [Fine-grained token form](https://github.com/settings/personal-access-tokens/new) · [GitHub token documentation](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)

To save a named connection, give the owner this command with the actual repository, connection name and issue number. Omit `--issue` if preparing a publication with no existing source issue. The owner enters the token at the hidden prompt in their private local terminal. `token-add` verifies identity and read access and stores the secret in the OS credential store. Add `--remember-connection` if the owner wants it selected by default for this repo. Use the reported `token:NAME` to continue.

```sh
python3 "$skill_dir/scripts/github_connection.py" token-add \
  --repo "$repo" --name "$connection_name" --issue "$issue_number"
```

For session-only use, or if secure storage is unavailable, give the owner the exact original importer or publication command with `--connection prompt` to run in their private terminal. The prompt keeps input hidden and the token lives for that command only. A token already supplied privately in the command's environment can be selected as `env:GH_TOKEN` or `env:GITHUB_TOKEN`. Direct calls can specify a reference and otherwise report setup errors without prompting. Keep token values out of chat, tool arguments, files, and logs. The local helper passes credentials only to the relevant GitHub CLI subprocesses.

## Verify and continue

Show the owner the repository and verified GitHub login before the first tracker request. The commands print that pairing before their repository reads. To check setup separately, run `verify` with the chosen reference and include `--issue` for the existing issue that prompted the request.

```sh
python3 "$skill_dir/scripts/github_connection.py" verify \
  --repo "$repo" --connection "$connection" --issue "$issue_number"
```

If an inherited token is invalid or conflicts with the selected connection, report the variable named by the helper. Have the owner correct or unset that variable privately, explicitly choose the intended environment connection, or authorize `--ignore-environment` with the intended CLI or named token connection. Use that same choice to retry the original command. For a denied request, report the verified login, repository and failed read or write. Check access to that repository and the required **Issues** permission. Any change in publication connection requires owner approval for that publication. A denied import stays with the selected credential until the owner chooses a different one.

After setup, report the verified login and the outcome of the repository access check. Continue the original [issue import](afk.md#import-github-issues) or [planning stage](discovery.md#publish-planning-artifacts-to-github) with the same reference and any explicit environment decision. Local Markdown runs and AFK recovery from saved snapshots proceed offline.
