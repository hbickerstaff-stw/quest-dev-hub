# quest-ai-orchestrator

The starting point for AI-assisted work across the Quest services. Start OpenCode from this repository's root.

It provides:

- **A service catalog** (`catalog/`): what each service is, its contracts and dependencies. No local paths.
- **Per-engineer mapping** (`bin/qai`): finds your checkouts by git remote, wherever they live, and generates your OpenCode references and permissions.
- **Agents, skills and commands** (`.agentic/`, `.opencode/`): specialist reviewers, `/scope`, `/impact`, `/review-service`, `/setup` and `/timesheet`.

Specs live in a separate repository, `quest-ai-speckit`, which this one uses as a reference.

## Getting started

1. Clone this repository and `quest-ai-speckit`, plus the service repositories you work on, anywhere you like.
2. From this repository's root, run:
   ```bash
   bin/qai init --scan ~/code
   ```
   Use `--scan` once per folder that holds checkouts, and `--speckit <path>` if `quest-ai-speckit` isn't found.
3. Start OpenCode here (`opencode`) and run `/setup` for a guided version of the above, optional timesheet setup and a health check.

## Requirements

| Tool | Required? | Used for |
| --- | --- | --- |
| `git`, `python3` | Yes | `bin/qai` and the timesheet scripts (standard library only, nothing to install) |
| [OpenCode](https://opencode.ai) | Yes | Agents, skills and commands |
| [Trivy](https://trivy.dev) | Recommended | Secret, misconfiguration and dependency scanning by `security-reviewer` |
| [Semgrep](https://semgrep.dev) | Recommended | Static analysis of source code by `security-reviewer` |

The scanners are optional: without them, `security-reviewer` falls back to manual review and says so. When installed, the agent asks before each scan, and results are only printed in the session.

### Installing the scanners (no sudo)

Both install into `~/.local/bin`, which must be on your `PATH`.

**Trivy**

```bash
curl -sfL https://raw.githubusercontent.com/aquasecurity/trivy/main/contrib/install.sh \
  | sh -s -- -b ~/.local/bin
trivy --version
```

The first scan downloads Trivy's vulnerability database (a few hundred MB) into `~/.cache/trivy`. Re-run the install command to update.

**Semgrep**

```bash
pipx install semgrep          # or: python3 -m pip install --user semgrep
semgrep --version
```

Run it with `--metrics=off` to turn off anonymous usage metrics. `--config auto` downloads rules from the Semgrep registry; your code is not uploaded.

### Scanners and Aikido

Aikido remains the scanner of record for deployed service code. Use the local scanners for this repository (which Aikido doesn't cover) and to check changes before you push. In service repositories, expect findings to overlap with Aikido; triage them there.

## Documentation

- [Using OpenCode with this repository](docs/using-opencode.md)
- [Scoping a feature to the services it touches](docs/how-to-scope-a-feature.md)
