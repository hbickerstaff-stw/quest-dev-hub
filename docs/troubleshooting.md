# Troubleshooting

Start with the health check, from this repository's root:

```bash
bin/qai doctor            # offline checks
bin/qai doctor --online   # also checks MCP servers, gh auth and repository access
```

- A `problem: <message>` line means something is broken. Any problem makes `bin/qai doctor` exit 1.
- A `warning: <message>` line is worth fixing but doesn't change the exit code.
- Every problem and warning has a stable code. The human output shows only the message; run `bin/qai doctor --json` (add `--online` for the network checks) to see the code, message and suggested fix for each one. The JSON format is in the [configuration reference](configuration-reference.md#machine-readable-output).

Each section below is one code: the exact message (values in braces are filled in), the cause and the fix.

## Workspace and Spec Kit

### `workspace-missing`

- **Type:** problem
- **Message:** ``local/workspace.yaml missing; run `bin/qai init` ``
- **Cause:** `local/workspace.yaml` does not exist. You haven't registered any checkouts on this machine yet.
- **Fix:** `bin/qai init --scan <dir>`, once for each folder that holds checkouts. See [Getting started](getting-started.md#3-register-your-checkouts).

### `speckit-not-set`

- **Type:** problem
- **Message:** `quest-ai-speckit not set or has no .specify/: {speckit}`
- **Cause:** No `quest-ai-speckit` path is registered, or the registered folder has no `.specify/` directory.
- **Fix:** `bin/qai set-path quest-ai-speckit=<path>` with a checkout that has `.specify/`.

### `speckit-skills-missing`

- **Type:** problem
- **Message:** `no .github/skills in {speckit}; Spec Kit skills will not load`
- **Cause:** The registered `quest-ai-speckit` checkout has no `.github/skills` directory, usually because it is out of date.
- **Fix:** Pull the latest `quest-ai-speckit` in that folder, then run `bin/qai doctor` again.

### `speckit-origin-mismatch`

- **Type:** problem
- **Message:** `quest-ai-speckit origin {actual} is not one of {expected} in config/hub.yaml`
- **Cause:** The registered checkout's git origin is not one of the repositories listed under `speckit.repos` in `config/hub.yaml`.
- **Fix:** `bin/qai set-path quest-ai-speckit=<path>` with a checkout of one of the listed repositories.

## Service checkouts

### `service-not-in-catalog`

- **Type:** problem
- **Message:** `{name}: not in catalog`
- **Cause:** A service registered in `local/workspace.yaml` has no entry in `catalog/services/`, for example after it was renamed or removed.
- **Fix:** `bin/qai remove {name}`, or, if it is a new service, `bin/qai add-service {name} {path}`.

### `service-no-vue-implementation`

- **Type:** problem
- **Message:** `{name}: registered as a Vue checkout but the catalog has no Vue implementation; remove it and use {name}:react`
- **Cause:** The service exists only in React, but its checkout is registered under the plain name, which is for the Vue (or only) checkout.
- **Fix:** `bin/qai remove {name}`, then `bin/qai set-path {name}:react={path}`.

### `react-not-in-catalog`

- **Type:** problem
- **Message:** `{name}:react: not a React implementation in the catalog`
- **Cause:** A React checkout is registered for a service whose catalog entry has no `react` implementation.
- **Fix:** `bin/qai remove {name}:react`, or add a `react` implementation to `catalog/services/{name}.yaml` (see [Maintaining the catalog](how-to-scope-a-feature.md#maintaining-the-catalog)).

### `path-missing`

- **Type:** problem
- **Message:** `{name}: path missing {path}`, or `{name}:react: path missing {path}` for a React checkout
- **Cause:** The registered directory no longer exists: it was moved or deleted.
- **Fix:** `bin/qai set-path {name}=<path>` (or `{name}:react=<path>`) to point at the new location, or `bin/qai remove {name}` (or `{name}:react`).

### `origin-mismatch`

- **Type:** problem
- **Message:** `{name}: origin {actual} does not match catalog {expected}`, or `{name}:react: origin {actual} does not match catalog {expected}` for a React checkout
- **Cause:** The checkout's git origin is a different repository from the one in the catalog entry.
- **Fix:** Point the service at a checkout of `{expected}` with `bin/qai set-path {name}=<path>` (or `{name}:react=<path>`).

## Catalog and generated config

### `catalog-invalid`

- **Type:** problem
- **Message:** The catalog validation message, verbatim. There is one problem per message.
- **Cause:** A catalog entry fails validation, for example an implementation `status` that is not one of the four values, a missing or invalid `develop_in`, a repository listed twice, or `repo:` combined with `implementations:`. The rules are in [Maintaining the catalog](how-to-scope-a-feature.md#maintaining-the-catalog).
- **Fix:** Correct the entry under `catalog/services/`. If you didn't change the catalog, pull the latest `quest-dev-hub` or tell the catalog owner.

### `generated-config-missing`

- **Type:** problem
- **Message:** ``.opencode/opencode.jsonc not generated; run `bin/qai sync` ``
- **Cause:** The generated OpenCode config does not exist.
- **Fix:** `bin/qai sync`.

### `generated-config-stale`

- **Type:** problem
- **Message:** ``.opencode/opencode.jsonc is out of date with local/workspace.yaml, catalog/ or config/hub.yaml; run `bin/qai sync` ``
- **Cause:** The generated config differs from what `bin/qai sync` would write now, usually after you pulled catalog or `config/hub.yaml` changes, or after it was edited by hand.
- **Fix:** `bin/qai sync`. Never edit the generated file by hand.

## React workspace

These apply only once `quest-questdiy-workspace` is registered. Until then, doctor prints an informational line saying it is not registered, which is not a problem.

### `react-workspace-path-missing`

- **Type:** problem
- **Message:** `{alias}: path missing {react_workspace}`
- **Cause:** The registered workspace directory no longer exists.
- **Fix:** `bin/qai set-path {alias}=<path>`, or `bin/qai remove {alias}` if you no longer need it.

### `react-workspace-origin-mismatch`

- **Type:** problem
- **Message:** `{alias}: origin {actual} is not one of {expected} in config/hub.yaml`
- **Cause:** The workspace's git origin is not one of the repositories listed under `workspace.repos` in `config/hub.yaml`.
- **Fix:** `bin/qai set-path {alias}=<path>` with a checkout of one of the listed repositories.

### `react-workspace-agents-missing`

- **Type:** problem
- **Message:** `{alias}: no AGENTS.md in {react_workspace}`
- **Cause:** The workspace checkout has no `AGENTS.md`, usually because it is out of date.
- **Fix:** Pull the latest workspace in that folder.

Submodules that are not initialised are reported as an informational line, not a problem. That is fine if you don't work on them; otherwise run `git submodule update --init --recursive` in the workspace.

## Toolchain

### `python-missing`

- **Type:** warning
- **Message:** ``warning: `python` command not found; tools that call it need python3 or python-is-python3 (see docs)``
- **Cause:** There is no `python` command on your `PATH`. `bin/qai` itself uses `python3`, but the integrity gate and some workflows call `python`.
- **Fix:** ``install python-is-python3, or run `ln -s /usr/bin/python3 ~/.local/bin/python` (~/.local/bin must be on PATH)``. On Ubuntu, install the package with `sudo apt install python-is-python3`; the symlink needs no sudo.

### `tool-missing`

- **Type:** problem
- **Message:** `{tool}: not found; required by bin/qai and the agents`
- **Cause:** A required tool, `git`, `python3` or `opencode`, is not on your `PATH`.
- **Fix:** Install it and make sure it is on your `PATH`. See [Getting started](getting-started.md#1-install-the-prerequisites).

### `tool-optional-missing`

- **Type:** warning
- **Message:** `warning: {tool}: not found; needed for {purpose} (see README)`
- **Cause:** An optional tool is not on your `PATH`: `trivy` or `semgrep` (needed for `security-reviewer`), or `gh` (needed for `/deliver` and `gh auth status`).
- **Fix:** Install it if you need that feature. The scanners are covered in the [README](../README.md#installing-the-scanners-no-sudo); `gh` at [cli.github.com](https://cli.github.com).

### `tool-version-failed`

- **Type:** warning
- **Message:** ``warning: {tool}: `{tool} --version` {error}``, where `{error}` is `timed out after 5s`, `exited with code N` or the operating system's error text
- **Cause:** The tool was found, but running `{tool} --version` failed.
- **Fix:** Run `{tool} --version` in a terminal and check that the tool runs. A broken install or a wrapper script that waits for input are the usual causes.

## Connections (MCP, gh, repository access)

These checks run only with `bin/qai doctor --online`. See [Connecting services](connecting-services.md) for how to set each connection up.

### `mcp-list-failed`

- **Type:** problem
- **Message:** `` `opencode mcp list` {error}; MCP servers not checked ``, where `{error}` is `opencode not found`, `timed out after 30s`, `could not be run` or `exited with code N`
- **Cause:** Doctor could not run `opencode mcp list`, so it could not check any MCP server. Each expected server is shown as `not checked`.
- **Fix:** Run `opencode mcp list` in a terminal and fix what it reports. If it hangs, see [OpenCode service stuck](#opencode-service-stuck).

### `mcp-server-missing`

- **Type:** problem
- **Message:** `mcp {name}: not configured in OpenCode`
- **Cause:** A server listed under `mcp_servers` in `config/hub.yaml` does not appear in `opencode mcp list`.
- **Fix:** `opencode mcp add {name} --global --url <url from the team>`, then sign in. See [Add a server](connecting-services.md#add-a-server). Use the name exactly as shown.

### `mcp-server-needs-auth`

- **Type:** problem
- **Message:** `mcp {name}: needs authentication`
- **Cause:** The server is configured but you are not signed in, or your sign-in has expired.
- **Fix:** Run `/mcps` in the OpenCode TUI, select the server and sign in. See [MCP sign-in](#mcp-sign-in).

### `mcp-server-not-connected`

- **Type:** problem
- **Message:** `mcp {name}: {status}`, where `{status}` is `failed`, `disabled` or `unknown`
- **Cause:** The server is configured but failed to connect, is disabled in your config, or reported a state doctor doesn't recognise.
- **Fix:** depends on `{status}`:
  - `failed` or `unknown`: ``run /mcps in the OpenCode TUI to check {name} (see docs/connecting-services.md)``. See [Connecting services](connecting-services.md#mcp-servers-github-and-atlassian).
  - `disabled`: ``set "enabled": true (or remove "enabled": false) for {name} in your global OpenCode config (~/.config/opencode/opencode.jsonc), then re-run `bin/qai doctor --online` ``.

### `mcp-output-unparsed`

- **Type:** warning
- **Message:** `` warning: could not parse `opencode mcp list` line {n} ({length} chars) ``, where `{n}` is the line number and `{length}` its length. The line's content is not shown.
- **Cause:** A line of `opencode mcp list` output didn't match the expected format, probably because a newer OpenCode changed it. The header (`MCP Servers`), the footer (such as `2 server(s)`), box-drawing lines and URL-only lines are skipped silently and never produce this warning, including when they are prefixed with box characters such as `│` or `└`.
- **Fix:** Report it to the `quest-dev-hub` maintainers with your `opencode --version`. Check the server's state yourself with `opencode mcp list` meanwhile.

### `gh-not-authenticated`

- **Type:** warning
- **Message:** `` warning: gh: `gh auth status` failed; /deliver cannot open pull requests ``
- **Cause:** `gh` is installed, but `gh auth status` failed or timed out: you are not signed in. If `gh` is not installed, this check is skipped and you get `tool-optional-missing` instead.
- **Fix:** `gh auth login`. You only need this for `/deliver`.

### `repo-access-failed`

- **Type:** problem
- **Message:** `{alias}: cannot reach origin {owner/repo}`, or `{alias}: cannot reach origin (no origin)` when the checkout has no `origin` remote
- **Cause:** `git ls-remote origin HEAD` failed or timed out (after 15 seconds) for that checkout. Doctor runs it so that it can never prompt and repository-local config can't run code: with no controlling terminal; with `GIT_TERMINAL_PROMPT=0`, `SSH_ASKPASS_REQUIRE=never` and `GCM_INTERACTIVE=never`; with askpass programs disabled (`core.askPass`, `GIT_ASKPASS`, `SSH_ASKPASS`); with `-c core.fsmonitor=false -c core.hooksPath=/dev/null`; and with only the `https` and `ssh` transports allowed. A repository-local `core.sshCommand` is ignored: the ssh command is your `GIT_SSH_COMMAND` or `GIT_SSH` if set, otherwise your global or system `core.sshCommand`, otherwise `ssh -o BatchMode=yes -o ConnectTimeout=10`. Anything that would need a passphrase, host-key confirmation, askpass dialog or sign-in window fails the check instead.
- **Fix:**
  - SSH: a key with a passphrase must already be loaded in your ssh agent (`ssh-add`). A new host key must already be in `~/.ssh/known_hosts`.
  - SSH with a per-repository key: if the checkout relies on a repository-local `core.sshCommand` to pick its key, the check may now fail because that setting is ignored (unless your ssh agent or default key also works for that host). Use a host alias in `~/.ssh/config` with a remote such as `git@github-work:Org/repo.git`, or set `core.sshCommand` globally.
  - HTTPS: a configured `credential.helper` still runs. One that needs interaction, such as Git Credential Manager, fails rather than opening a window. Run a normal `git fetch` in that checkout once to sign in.
  - A remote that uses a transport other than `https` or `ssh` (for example `file://` or `git://`) always fails the check.
  - Then try `git -C <path> ls-remote origin HEAD` yourself. See [Repository access](connecting-services.md#repository-access).

## Other issues

### status shows `?` or `MISSING`

`bin/qai status` has no codes of its own and always exits 0 (unless `local/workspace.yaml` is missing; see [`workspace-missing`](#workspace-missing)).

- `MISSING <path>`: the registered folder no longer exists. Doctor reports it as [`path-missing`](#path-missing) or [`react-workspace-path-missing`](#react-workspace-path-missing).
- `?`: git could not read that column, for example because the folder is not a git repository or a git call timed out after 10 seconds.
- `fetch failed` or `fetch timed out` in `NOTE` (with `--fetch`): the fetch did not succeed within 30 seconds; check access as for [`repo-access-failed`](#repo-access-failed).

Run `bin/qai doctor` (or `bin/qai doctor --online` for access problems) and follow the fix for the code it reports. If doctor finds nothing, run `git status` in that checkout to see what git says. See [Check your checkouts](configuration-reference.md#check-your-checkouts).

### bin/qai sync refuses the hub path

`bin/qai sync` writes permission rules that contain the absolute path of this `quest-dev-hub` checkout. It refuses to run if that path contains glob characters (`*`, `?`, `[`, `]`), whitespace, or any of the shell metacharacters `` ' " $ ` ; & | < > ( ) \ ``, printing:

```text
refusing to sync: the quest-dev-hub path {path} contains characters that would make the generated permission rules unsafe (glob characters, whitespace or shell metacharacters); move or clone it to a plain path
```

Move or clone the repository to a plain path, then run `bin/qai sync` again.

`bin/qai sync` first prints `hub: <path>`. This is the resolved path, with any symlinks followed, and it is the path the generated `bin/qai` rules use. If you reach the repository through a symlink, agents must use the resolved path: a command that uses the symlinked path doesn't match the rules, so it prompts, or is denied for the `setup` agent. Open OpenCode from the resolved path to avoid this.

### OpenCode service stuck

If `opencode mcp list` hangs or OpenCode stops responding:

```bash
opencode service status
opencode service restart
```

### MCP sign-in

Sign in to MCP servers only through `/mcps` in the OpenCode TUI. Never paste tokens into a chat or a committed file, and never ask an agent to run `opencode mcp auth`: sign-in is a step you do yourself.

### `python` missing on Ubuntu

Ubuntu ships `python3` but not `python`. Install `python-is-python3`, or without sudo:

```bash
ln -s /usr/bin/python3 ~/.local/bin/python
```

`~/.local/bin` must be on your `PATH`.
