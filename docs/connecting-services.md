# Connecting GitHub, Atlassian and your repositories

Some commands talk to GitHub and Jira or Confluence. This guide covers the three kinds of access they need and how to check them.

| Connection | Configured in | How you sign in |
| --- | --- | --- |
| `github` MCP server | Your global OpenCode config, `~/.config/opencode/opencode.jsonc` | OAuth, through `/mcps` in OpenCode |
| `atlassian` MCP server | Your global OpenCode config | OAuth, through `/mcps` in OpenCode |
| GitHub CLI (`gh`), optional: only `/deliver` needs it | `gh` itself | `gh auth login` |
| Git access to service repositories | Your SSH keys or HTTPS credentials | Your usual git setup |

The MCP servers are not configured in this repository, so no credentials or personal settings are ever committed. The servers every engineer is expected to have are listed under `mcp_servers` in `config/hub.yaml` (see the [configuration reference](configuration-reference.md#confighubyaml)).

## Which command needs what

| Command | Atlassian MCP | GitHub MCP | `gh` CLI | Git access |
| --- | --- | --- | --- | --- |
| `/investigate` | Yes | | | |
| `/post-comment` | Yes | | | |
| `/timesheet` | Yes | | | |
| `/deliver` | | Yes | Yes | Yes (push to `feature/*`) |
| `/setup timesheets` | Optional: looks up your Atlassian account ID, or asks you for it | | | |
| `/scope`, `/impact`, `/review-service` | | | | |
| `bin/qai init`, `bin/qai status --fetch`, `bin/qai doctor --online` | | | | Yes |

Commands without a mark only need your registered checkouts. `bin/qai status` without `--fetch` is local only; `--fetch` runs `git fetch --quiet` in each existing checkout, which updates remote-tracking refs and never your working tree.

`bin/qai status --fetch` fetches with the same no-prompt settings as `doctor --online` (see [Repository access](#repository-access)) and a 30-second timeout per checkout. A checkout it can't fetch shows `fetch failed` or `fetch timed out` in the `NOTE` column, without git's error output; the command still exits 0. See [Check your checkouts](configuration-reference.md#check-your-checkouts).

## MCP servers: GitHub and Atlassian

### Add a server

Get the server URL from the team, then run, once per server:

```bash
opencode mcp add github --global --url <github MCP URL from the team>
opencode mcp add atlassian --global --url <atlassian MCP URL from the team>
```

`--global` writes the server to `~/.config/opencode/opencode.jsonc`. Use the names `github` and `atlassian` exactly: agent permissions and `bin/qai doctor --online` refer to them by name.

Config changes reload live, so there is no need to restart OpenCode.

### Sign in with OAuth

Both servers are remote and use OAuth:

1. In the OpenCode TUI, run `/mcps`.
2. Select the server and complete the sign-in in your browser.
3. Repeat for the other server.

Use OAuth wherever a server offers it, rather than an API key or personal access token.

### If a server needs a header instead

If a server only supports header-based authentication, keep the token in an environment variable and refer to it with `{env:VAR}`. Never put the token itself in the config file. For example, in `~/.config/opencode/opencode.jsonc`:

```jsonc
{
  "mcp": {
    "example": {
      "type": "remote",
      "url": "<URL from the team>",
      "headers": { "Authorization": "Bearer {env:EXAMPLE_MCP_TOKEN}" }
    }
  }
}
```

### What the agents may do with them

GitHub and Atlassian tools ask before each call, except where an agent allows specific read tools, and some write tools are denied for every agent. See [Permissions](using-opencode.md#permissions).

## GitHub CLI

`gh` is optional. Only `/deliver` uses it, to open draft pull requests, and only through an allowlist (`pr create --draft`, `pr view`, `pr list`, `repo view`, `auth status`). If you will use `/deliver`, install it from [cli.github.com](https://cli.github.com) and sign in:

```bash
gh auth login
gh auth status
```

Without `gh`, `bin/qai doctor` prints a `tool-optional-missing` warning and `--online` skips the `gh auth status` check. If `gh` is installed but not signed in, `--online` prints a `gh-not-authenticated` warning. Neither changes the exit code. See [Troubleshooting](troubleshooting.md#gh-not-authenticated).

## Repository access

`bin/qai init` finds checkouts that are already on disk, but you need SSH or HTTPS access to clone the repositories, fetch them, and for `/deliver` to push feature branches. Use whichever your git setup already uses. Remotes are matched on the trailing `owner/repo`, so SSH host aliases such as `git@github-work:Org/repo.git` work.

To check one repository by hand:

```bash
git -C <path> ls-remote origin HEAD
```

`bin/qai doctor --online` runs the same command for every registered checkout, with a 15-second timeout. `bin/qai status --fetch` uses the same settings for its fetches.

Every git command `bin/qai` runs, local or network, passes `-c core.fsmonitor=false -c core.hooksPath=/dev/null`, so a repository's fsmonitor command and hooks never run during `status`, `doctor`, `doctor --online` or `status --fetch`.

The network git calls can also never prompt:

- They run with no controlling terminal, so ssh cannot ask for a passphrase or to confirm a host key.
- They set `GIT_TERMINAL_PROMPT=0`, `SSH_ASKPASS_REQUIRE=never` and `GCM_INTERACTIVE=never`.
- They disable askpass programs (`core.askPass`, `GIT_ASKPASS` and `SSH_ASKPASS`), so no askpass dialog opens, including the one the VS Code terminal sets through `GIT_ASKPASS`.
- They allow only the `https` and `ssh` transports.
- They ignore a repository-local `core.sshCommand`. The ssh command is your `GIT_SSH_COMMAND` or `GIT_SSH` if set; otherwise your global or system `core.sshCommand`; otherwise `ssh -o BatchMode=yes -o ConnectTimeout=10`.

As a result:

- A key with a passphrase must already be loaded in your ssh agent.
- If you choose a different SSH key per repository, don't do it with a repository-local `core.sshCommand`. Use a host alias in `~/.ssh/config` and a remote such as `git@github-work:Org/repo.git` (remotes are matched on the trailing `owner/repo`, so this works), or set `core.sshCommand` globally.
- A configured `credential.helper` still runs for HTTPS remotes, so HTTPS access keeps working. This is a residual risk: the helper is a program from your git config. One that needs interaction, such as Git Credential Manager, fails the check instead of opening a window. Run a normal `git fetch` in that checkout once to sign in.

A checkout doctor can't reach is reported as `repo-access-failed`; see [Troubleshooting](troubleshooting.md#repo-access-failed).

## Check that it works

| Check | Expected |
| --- | --- |
| `opencode mcp list` | `✓ github  connected` and `✓ atlassian  connected` |
| `gh auth status` (only if you use `/deliver`) | Logged in to `github.com` |
| `bin/qai doctor --online` | Exit code 0 and `no problems found`. It checks `opencode mcp list` against `mcp_servers` in `config/hub.yaml`, runs `gh auth status` (skipped if `gh` is not installed) and runs `git ls-remote` for each registered repository |

In the `connections:` section, each expected server shows as `mcp <name>: connected`. A server that is not configured is `mcp-server-missing`; one that needs sign-in is `mcp-server-needs-auth`; one that is failed, disabled or unknown is `mcp-server-not-connected`. For `mcp-server-needs-auth`, sign in with `/mcps`. For `mcp-server-not-connected`, the fix depends on the status: if it is `failed` or `unknown`, run `/mcps` in the OpenCode TUI to check the server; if it is `disabled`, set `"enabled": true` (or remove `"enabled": false`) for that server in your global OpenCode config (`~/.config/opencode/opencode.jsonc`), then re-run `bin/qai doctor --online`. Every code is explained in [Troubleshooting](troubleshooting.md#connections-mcp-gh-repository-access).
