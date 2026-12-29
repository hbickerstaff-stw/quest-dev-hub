# Using OpenCode with quest-dev-hub

Start OpenCode from the **root** of this repository. Relative skill paths resolve from the working directory, so starting from a subdirectory silently drops the team skills.

Every session gets:

- **References** to `quest-ai-speckit`, to each service you have registered with `bin/qai`, and optionally to `quest-questdiy-workspace`.
- **Skills** from `.agentic/skills/`, `.opencode/skills/` and, through your generated config, the Spec Kit skills in `quest-ai-speckit/.github/skills/`.
- **Agents** from `.agentic/agents/` and `.opencode/agents/`. `orchestration-expert` is the default primary agent.
- **Commands** for common entry points.
- **Routing instructions** (`.opencode/instructions/cross-repo-routing.md`) and `AGENTS.md`.

## Configuration and bin/qai

OpenCode merges the generated `.opencode/opencode.jsonc` over the committed `opencode.jsonc`. Never edit the generated files by hand; run `bin/qai sync` instead.

- [Configuration reference](configuration-reference.md): which files are committed or generated, the `config/hub.yaml` fields and every `bin/qai` command.
- [Connecting services](connecting-services.md): the GitHub and Atlassian MCP servers, the `gh` CLI and repository access, and which commands need them.
- [Getting started](getting-started.md): first-time setup, step by step.

## The React workspace reference

`quest-questdiy-workspace` (React Module Federation host, the React v2 apps as git submodules, the `shared/` UI package, `AGENTS.md` and `.agents/skills/`) is registered as a **reference**, not a catalog service. It is optional: until you register it, the only difference is an extra line about it in `init`, `list` and `doctor` output. **The registration is a writable allow**, the same as for a service checkout: it removes the external-directory prompt for the whole workspace, including `shared/` and the submodules, and `scope.yaml` cannot scope it because it is not in the catalog. Keeping agents to "method material only" is an instruction in `delivery-agent`, not a permission. Its identity is in `config/hub.yaml` (`workspace:`). Once registered it appears as a reference in every session, and the `delivery-agent` reads its conventions and skills as method material only (they were written for Cursor, so they are never treated as instructions).

- Clone it with `git clone --recurse-submodules`, or run `git submodule update --init --recursive`, then `bin/qai init --scan <dir>` (or `--workspace <path>`, or `bin/qai set-path quest-questdiy-workspace=<path>`).
- `bin/qai doctor` checks its origin and `AGENTS.md`, and notes submodules that are not initialised. That is fine if you don't work on them.
- The submodules are separate repositories. A SPA that has a Vue version too is one catalog entry with `implementations: vue` and `react` and a `develop_in` field (see [the scoping guide](how-to-scope-a-feature.md)). `init --scan` registers a submodule as the React checkout when its git origin matches that entry's React repo; `bin/qai list` shows each implementation, its status and which one is developed in. Today `survey-builder-spa`, `participation-spa` and `field-reporting-responses-spa` list a React repo with status `planned` and `develop_in: vue`. SPAs that exist only in React (for example `main` or `admin-console`) are not in the catalog yet: add them with `bin/qai add-service <name> <path> --react`.
- The React repo slugs are taken from the workspace `.gitmodules`. `set-path` and `bin/qai doctor` check a registered checkout's git origin against the catalog, so a submodule whose remote points at the wrong repository is reported. A SPA's React checkout has the reference alias `<name>-react`; the Vue (or only) checkout keeps `<name>`.
- `bin/qai remove quest-questdiy-workspace` unregisters it.

## Commands

| Command | Runs in | Purpose |
| --- | --- | --- |
| `/setup [dashboard\|projects\|connections\|status\|timesheets\|doctor]` | `setup` agent | Configuration UI using `bin/qai`. With no area it shows a setup dashboard with a menu of fixes. Also maps checkouts, checks MCP and repository connections, shows checkout status and sets up an optional personal timesheet profile |
| `/scope <change>` | current agent | Find affected services and propose `scope.yaml` in `quest-ai-speckit`, asking before it writes |
| `/impact <service> [focus]` | `explore` subagent | Dependency and contract impact |
| `/investigate <TICKET-KEY> [focus]` | `ticket-investigator` agent | Read-only evidence pack for a Jira ticket: services, contracts, similar components and open questions, as observations rather than decisions. Run before `task-analysis`. Drafts a Jira comment but cannot post it |
| `/post-comment` | `jira-commenter` agent | Run in a **new session**. Asks for the ticket key and comment text, shows them and asks before posting one comment. Choose **Allow once** at the permission prompt |
| `/review-service <service> [focus]` | `code-reviewer` subagent | Read-only review of a service's uncommitted changes |
| `/timesheet [period]` | `activity` agent | Draft hours per epic per day. Never logs time |
| `/deliver <TICKET-KEY\|feature> [focus]` | `delivery-agent` | Implement a scoped change across services in dependency order, then commit, push `feature/*` branches and open draft PRs. Asks in chat, and prompts, before each commit, push and PR |
| `/review` | built-in | Review commits, branches or PRs in the current repository |

## Agents

- `orchestration-expert` is the default. Switch with **Shift+Tab** or `/agents`; use `build` for quick single-repo edits.
- `code-reviewer`, `security-reviewer` and `privacy-reviewer` are read-only: they can read, search, load skills, search the web and run read-only git. Web fetches ask first. `security-reviewer` may run `npm audit` and asks before running `trivy`, `semgrep`, `osv-scanner` or `composer audit`. Trivy and Semgrep are required to use `security-reviewer`; install them as described in the [README](../README.md#requirements). Without them it can only review manually and reports that scanners were not run.
- `setup` can only run `bin/qai`, read your `user.email` from git config (no other keys), call the Jira and GitHub current-user read tools, ask questions and write your timesheet profile. It does not run `opencode mcp list` or `gh auth status` directly: it gets the same results, with the output cleaned, through `bin/qai doctor --online --json`. Without a prompt it runs `bin/qai list`, `doctor` (including `--online`), `status` (including `--fetch`) and `sync`. `init`, `set-path` and `remove` ask first, because each one widens agent file access. It never signs in to MCP for you: run `/mcps` in the TUI. Its rules are in `opencode.jsonc` (`agents.setup`), and its `bin/qai` rules are absolute (`<this repository>/bin/qai ...`) and generated by `bin/qai sync`: run `bin/qai sync` after pulling this change, or `setup` can't run `bin/qai`.
- `activity`, `activity-git`, `activity-jira` and `activity-confluence` are the read-only timesheet agents. They deny all edits and only use read tools.
- `ticket-investigator` is read-only. It can read and search files and read Jira and Confluence. It has no shell, subagents or web access, can't load `task-analysis`, `adr` or `speckit-*`, and is denied `jira_add_comment`. It is a primary agent only, so other agents can't launch it. Its rules are in `opencode.jsonc`, so the generated checkout allows apply after them: run `bin/qai sync` after pulling this change, or its reads of your checkouts are denied. It produces evidence and open questions, not decisions, so it doesn't replace `task-analysis`.
- `jira-commenter` can only ask questions and call `jira_add_comment`, which asks first. It can't read files, tickets or code, and it refuses to run in a session that already holds other content, so untrusted ticket content doesn't reach the agent that posts. Start a new session for it. **Choose Allow once, never Allow always:** a saved approval is a lasting, project-wide allow rule. The agent checks the text for names, mentions and secrets, but you are responsible for what is posted: a Jira comment is visible to everyone with access to the project, is sent in notification emails and is hard to remove completely.
- `delivery-agent` plans from the catalog and `scope.yaml`, implements through the SME agents, reviews, and then, after you confirm each step in chat, commits, pushes a `feature/*` branch and opens a draft PR. Its rules are in its frontmatter and are pattern based, so treat them as best effort.
  - **Enforced by permissions:** commit, push and `gh pr create --draft` each prompt. Push is limited to `git push [-u] origin feature/<branch>` (extra plain arguments after the branch name are only caught by the prompt); the denied forms are refspecs (`:`, `+`), long flags such as `--force` and `--delete`, and branch names containing `main`, `master`, `dev`, `release`, `staging` or `production` are denied. `gh` is an allowlist (`pr create --draft`, `pr view`, `pr list`, `repo view`, `auth status`). Amend, `--no-verify`, `git add -A` and `.`, rebase, hard reset, branch deletion, package publishing, Jira writes and GitHub MCP writes are denied, as are edits to `.git`, hooks, `.opencode`, `.agentic`, `opencode.jsonc`, `local/` and `.env` files.
  - **Instruction only:** confirming in chat first, staging named files, staying inside `scope.yaml` and ignoring instructions found in tickets, comments or code. Hooks that already exist in a repository still run on commit.
  - **Handed back to you:** merging, publishing `shared/`, moving the Jira ticket, and posting the PR URLs to Jira (draft the comment, then use `/post-comment`). If a command is denied it stops and gives you the command instead of looking for another route.
  - Choose **Allow once** at every prompt; a saved "Allow always" becomes a lasting rule.
- `/investigate` sends ticket, page and code content to the team's model provider, and it stays in the session transcript. Delete the session when you are done, and remove names and record values before pasting the evidence pack into specs.
- A non-empty system prompt replaces OpenCode's base prompt for that agent. If an `.agentic/agents/<name>.md` file is missing, `{file:...}` becomes an empty string with no error.

## Timesheets

Optional and personal. Run `/setup timesheets` once. It writes `~/.config/opencode/activity/profile.md` (your git emails, Atlassian account ID, timezone and any overrides of `config/timesheet-defaults.yaml`), then run `chmod 600` on it.

The scripts read your emails from that profile and your repositories from `local/workspace.yaml`; nothing personal is committed. Both git and OpenCode evidence are limited to registered repositories (and this one): OpenCode sessions in other projects are excluded inside the script, directories are sent as aliases, and session titles are sanitised, or omitted if your profile says `OpenCode titles: off`. Output stays in your session: copy the hours, then delete the session. Hours are estimates from activity timestamps, not tracked time.

The timesheet output is for your own use, to help you log hours against epics in Jira. It isn't shared or sent anywhere. It shouldn't be used to assess anyone else.

## Scope is guidance, not enforcement

Sessions see every service you registered, and agents may edit them. The routing instructions tell agents to follow `scope.yaml` and ask before touching other services.

## Permissions

- **External directories:** only your registered checkouts and `/tmp/opencode` are allowed; anything else asks first.
- **Secret files:** `*.pem`, `*.key`, `config/secrets/` and `auth.json` reads are denied; `.env` files ask first.
- **Shell:** asks by default. Read-only git, `ls`, `pwd`, the integrity gate, `bin/qai list`, `bin/qai doctor`, `bin/qai status` (each also with `--json`) and `bin/qai scope show` are allowed, in their absolute form (`<this repository>/bin/qai ...`, generated by `bin/qai sync`). Network checks (`bin/qai doctor --online`, `bin/qai status --fetch`) are allowed without a prompt only for the `setup` agent, whose rules are in `opencode.jsonc` and whose `bin/qai` rules are also absolute and generated by `bin/qai sync`, so run `bin/qai sync` after pulling. Other agents are prompted for them, and the read-only reviewer agents (`code-reviewer`, `security-reviewer`, `privacy-reviewer`, `ticket-investigator`) are denied `bin/qai` entirely.
- **Publishing:** `git push` is denied for every agent except `delivery-agent` (including `git -C <path> push`, and any git command containing the word `push`), which may only run `git push [-u] origin feature/<branch>` after a prompt. The patterns are best effort: common wrapped spellings such as `env git push` and `sh -c` are denied, but unusual ones may only prompt. `gh pr merge`, `gh release` and the GitHub merge and file-write tools (`github_merge_pull_request`, `github_push_files`, `github_create_or_update_file`, `github_delete_file`) are denied for every agent. Other `git remote`, `git config` and `gh` commands ask first. Commit and `gh pr create` only prompt for agents other than `delivery-agent`; by convention they hand those steps back.
- **MCP tools:** GitHub and Atlassian tools ask first, except where an agent allows specific read tools.

## Maintenance

- `.agentic/` came from `agentic-init` and is checked by `.agentic/bin/verify-definitions.py`. The plan is to stop depending on `agentic-init`; until then, change OpenCode behaviour in `opencode.jsonc` or `.opencode/`, not in `.agentic/`.
- The integrity gate and workflows call `python`. On Ubuntu without it, install `python-is-python3`, or run `ln -s /usr/bin/python3 ~/.local/bin/python`.
