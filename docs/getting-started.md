# Getting started

Follow these steps in order. If a step fails, see [Troubleshooting](troubleshooting.md).

## 1. Install the prerequisites

| Tool | Required? | Used for | Check |
| --- | --- | --- | --- |
| `git` | Yes | Cloning, `bin/qai init`, fetches | `git --version` |
| `python3` | Yes | `bin/qai` and the timesheet scripts (standard library only) | `python3 --version` |
| [OpenCode](https://opencode.ai) | Yes | Agents, skills and commands | `opencode --version` |
| [GitHub CLI](https://cli.github.com) (`gh`) | Optional; needed for `/deliver` | `/deliver` opens draft pull requests with it | `gh --version` |
| [Trivy](https://trivy.dev) | Required to use `security-reviewer` | Secret, misconfiguration and dependency scanning | `trivy --version` |
| [Semgrep](https://semgrep.dev) | Required to use `security-reviewer` | Static analysis of source code | `semgrep --version` |

You also need SSH or HTTPS access to the GitHub repositories you work on. Install the scanners as described in the [README](../README.md#installing-the-scanners-no-sudo); everything else works without them. A missing `trivy`, `semgrep` or `gh` is a `bin/qai doctor` warning, not a problem.

The integrity gate and some workflows call `python`. On Ubuntu without it, install `python-is-python3`, or run `ln -s /usr/bin/python3 ~/.local/bin/python`.

## 2. Clone the repositories

Clone into any folder layout you like; `bin/qai` finds checkouts by their git remote, not their path. A single folder such as `~/code` keeps the next step short.

- **This repository**, `quest-dev-hub`.
- **`quest-ai-speckit`**, where all feature specs live (clone one of the repositories listed under `speckit.repos` in `config/hub.yaml`).
- **The service repositories you work on.** Each service's GitHub repository is the `repo:` (or, for a SPA with Vue and React versions, the `implementations:` repos) in `catalog/services/<name>.yaml`.
- **Optional:** `quest-questdiy-workspace`, only if you work on the React apps. Clone it with `git clone --recurse-submodules`.

## 3. Register your checkouts

From this repository's root:

```bash
bin/qai init --scan ~/code
```

- Add `--scan <dir>` once for each folder that holds checkouts.
- Add `--speckit <path>` if `quest-ai-speckit` isn't found, and `--workspace <path>` for the React workspace.
- If it reports "keeping X, also found Y", choose one with `bin/qai set-path <service>=<path>`.

This writes `local/workspace.yaml` and generates `.opencode/opencode.jsonc`. Neither is committed. See the [configuration reference](configuration-reference.md) for what each file holds.

## 4. Connect GitHub and Atlassian (MCP)

The `github` and `atlassian` MCP servers go in your **global** OpenCode config, not in this repository. Add each one and sign in with OAuth, as described in [Connecting services](connecting-services.md#mcp-servers-github-and-atlassian). Get the server URLs from the team.

## 5. Optional: sign in to the GitHub CLI

Skip this step unless you will use `/deliver`, which opens draft pull requests with `gh`. If you use it, install `gh` and run:

```bash
gh auth login
gh auth status
```

## 6. Check everything

```bash
bin/qai doctor --online
```

The offline `bin/qai doctor` checks your toolchain, registered paths, git remotes, the catalog, the generated config and your timesheet profile. `--online` adds a `connections:` section: your MCP servers, `gh auth status` (skipped if `gh` is not installed) and whether you can reach each registered repository with `git ls-remote`, without credential prompts.

Fix every `problem:` line before going further; any problem makes doctor exit 1. `warning:` lines don't change the exit code: warnings about Trivy or Semgrep only matter for `security-reviewer`, and about `gh` only for `/deliver`. Each problem and warning is explained in [Troubleshooting](troubleshooting.md).

## 7. Start OpenCode and run `/setup`

```bash
opencode
```

Start it from the **root** of this repository: relative skill paths resolve from the working directory, so starting from a subdirectory silently drops the team skills.

Run `/setup` (guided). It walks through registering checkouts, optional timesheet setup and a health check, so you can use it to confirm or redo steps 3 to 6.

## 8. Try a first `/scope`

Describe a change in plain words:

```text
/scope Add a CSV export to the responses page
```

The agent reads the catalog, proposes which services the change touches and drafts a `scope.yaml` in `quest-ai-speckit`, asking before it writes anything. Then check the impact report:

```bash
bin/qai scope show --feature <feature>
```

The [scoping guide](how-to-scope-a-feature.md) covers the full per-feature workflow, and [Using OpenCode](using-opencode.md) lists every command and agent.

## What good looks like

`bin/qai doctor --online` exits 0 and ends with `no problems found`. On a healthy machine without `gh` it prints, for example:

```text
toolchain:
  git: git version 2.34.1
  python3: Python 3.10.12
  opencode: opencode v2.7.0
  trivy: Version: 0.77.0
  semgrep: 1.190.0
  gh: not found
warning: gh: not found; needed for /deliver and gh auth status (see README)
timesheet profile: present
connections:
  mcp github: connected
  mcp atlassian: connected
  gh auth: skipped (gh not found)
  quest-ai-speckit: ok (<owner>/quest-ai-speckit)
  questions: ok (stagwell-marketing-cloud/quest-questdiy-questions)
no problems found
```

There is one repository line for each registered checkout. Without `--online`, the `connections:` section is absent. If `quest-questdiy-workspace` is not registered, a line says it is optional; if you haven't run `/setup timesheets`, the profile line says `not set up`. Neither is a problem.

You should also see:

- `opencode mcp list` shows `✓ github  connected` and `✓ atlassian  connected`.
- `bin/qai list` shows each service you work on with a path.
- `bin/qai status` shows one row per checkout with its branch and ahead/behind, and no `MISSING` or `?` cells. See [Check your checkouts](configuration-reference.md#check-your-checkouts).
- In OpenCode, `orchestration-expert` is the active agent and your services appear as references.

## Recent changes

There is no changelog, so changes that affect setup are noted here.

- **`bin/qai doctor` reports stable codes.** Each problem and warning has a code, such as `tool-missing`, `python-missing`, `path-missing`, `generated-config-stale`, `mcp-server-not-connected` or `repo-access-failed`. Every code, with its message, cause and fix, is in [Troubleshooting](troubleshooting.md).
- **New options.** `bin/qai doctor --online` checks MCP servers, `gh auth status` and repository access without ever prompting. `bin/qai status` shows every checkout's branch and ahead/behind, and `--fetch` refreshes them first. `doctor`, `status` and `list` take `--json`; see [Machine-readable output](configuration-reference.md#machine-readable-output).
- **`gh` is optional.** Only `/deliver` needs it. Without it, doctor prints a `tool-optional-missing` warning and `--online` skips the `gh auth status` check.
- **A repository-local `core.sshCommand` is now ignored.** `bin/qai doctor --online` and `bin/qai status --fetch` use your `GIT_SSH_COMMAND` or `GIT_SSH`, then your global or system `core.sshCommand`, then batch-mode `ssh`. If a checkout picks its SSH key with a repository-local `core.sshCommand`, it may now show `repo-access-failed` (unless your ssh agent or default key also works for that host); switch to a host alias in `~/.ssh/config` or a global `core.sshCommand`. See [Repository access](connecting-services.md#repository-access).
- **`opencode` is now required.** `bin/qai doctor` exits 1 with `tool-missing` when `opencode`, `git` or `python3` is not on your `PATH`. A machine or CI image without OpenCode that passed before now fails. Install OpenCode there, or don't run `bin/qai doctor` in that environment.
