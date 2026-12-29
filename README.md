# quest-dev-hub

The starting point for AI-assisted work across the Quest services. Start OpenCode from this repository's root.

It provides:

- **A service catalog** (`catalog/`): what each service is, its contracts and dependencies. No local paths.
- **Per-engineer mapping** (`bin/qai`): finds your checkouts by git remote, wherever they live, and generates your OpenCode references and permissions.
- **Agents, skills and commands** (`.agentic/`, `.opencode/`): specialist reviewers, `/scope`, `/impact`, `/investigate`, `/post-comment`, `/review-service`, `/deliver`, `/setup` and `/timesheet`.

Specs live in a separate repository, `quest-ai-speckit`, which this one uses as a reference.

## Getting started

1. Clone this repository, `quest-ai-speckit` and your service repositories, then run `bin/qai init --scan ~/code`.
2. Connect the GitHub and Atlassian MCP servers, then check with `bin/qai doctor --online`. If you will use `/deliver`, also install `gh` and run `gh auth login`.
3. Start `opencode` in this repository's root and run `/setup`.

The full, step-by-step path is in [Getting started](docs/getting-started.md).

## Requirements

| Tool | Required? | Used for |
| --- | --- | --- |
| `git`, `python3` | Yes | `bin/qai` and the timesheet scripts (standard library only, nothing to install) |
| [OpenCode](https://opencode.ai) | Yes | Agents, skills and commands |
| [GitHub CLI](https://cli.github.com) (`gh`) | Optional; needed for `/deliver` | `/deliver` opens draft pull requests with it; sign in with `gh auth login`. Without it, `bin/qai doctor` prints a warning |
| [Trivy](https://trivy.dev) | Required to use `security-reviewer` | Secret, misconfiguration and dependency scanning |
| [Semgrep](https://semgrep.dev) | Required to use `security-reviewer` | Static analysis of source code |

Install both scanners before using the `security-reviewer` agent (directly, or through `orchestration-expert`, which delegates security reviews to it). Without them it can only do a manual review, and it will report that scanners were not run. The agent asks before each scan, and results are only printed in the session.

Everything else in this repository works without the scanners. If they are missing, `bin/qai doctor` prints a warning, not a problem.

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

Run it with `--metrics=off` to turn off anonymous usage metrics, and name rule sets explicitly, because `--config auto` refuses to run when metrics are off. Rules are downloaded from the Semgrep registry; your code is not uploaded. For example:

```bash
semgrep scan --metrics=off --config p/python --config p/security-audit --config p/secrets <path>
```

Semgrep skips files without an extension, such as `bin/qai`. To scan it, copy it to a temporary `qai.py` first.

### Scanners and Aikido

Aikido remains the scanner of record for deployed service code. Use the local scanners for this repository (which Aikido doesn't cover) and to check changes before you push. In service repositories, expect findings to overlap with Aikido; triage them there.

## Documentation

- [Getting started](docs/getting-started.md)
- [Connecting GitHub, Atlassian and your repositories](docs/connecting-services.md)
- [Using OpenCode with this repository](docs/using-opencode.md)
- [Scoping a feature to the services it touches](docs/how-to-scope-a-feature.md)
- [Configuration reference](docs/configuration-reference.md)
- [Troubleshooting](docs/troubleshooting.md)
