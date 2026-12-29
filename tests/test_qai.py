"""Tests for bin/qai. Standard library only: python3 -m unittest discover -s tests -v

Never touches the real local/workspace.yaml, real checkouts or the network.
"""

import sys

sys.dont_write_bytecode = True  # must be set before bin/qai is loaded

import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HUB = Path(__file__).resolve().parent.parent
QAI_PATH = HUB / "bin" / "qai"
TROUBLESHOOTING = HUB / "docs" / "troubleshooting.md"
TMP_ROOT = "/tmp/opencode" if os.path.isdir("/tmp/opencode") else None


def load_qai():
    loader = importlib.machinery.SourceFileLoader("qai", str(QAI_PATH))
    spec = importlib.util.spec_from_loader("qai", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


qai = load_qai()
SOURCE = QAI_PATH.read_text(encoding="utf-8")
CODE_CALL_RE = re.compile(r"\b(?:finding|problem|warn)\(\s*\"([^\"]+)\"")


class RegistryTest(unittest.TestCase):
    def test_every_code_used_in_source_is_registered(self):
        used = set(CODE_CALL_RE.findall(SOURCE))
        self.assertTrue(used, "regex found no finding/problem/warn calls")
        self.assertEqual(sorted(used - set(qai.DOCTOR_CODES)), [])

    def test_unknown_code_raises_key_error(self):
        with self.assertRaises(KeyError):
            qai.finding("no-such-code", "message", "fix")

    def test_finding_shape(self):
        self.assertEqual(qai.finding("path-missing", "m", "f"), {"code": "path-missing", "message": "m", "fix": "f"})

    def test_codes_are_kebab_case(self):
        for code in qai.DOCTOR_CODES:
            self.assertRegex(code, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class TroubleshootingGuideTest(unittest.TestCase):
    def test_every_code_is_documented(self):
        text = TROUBLESHOOTING.read_text(encoding="utf-8")
        missing = [code for code in qai.DOCTOR_CODES if f"`{code}`" not in text]
        self.assertEqual(missing, [])


class ParseMcpListTest(unittest.TestCase):
    def parse_one(self, line):
        servers, unparsed = qai.parse_mcp_list(line)
        self.assertEqual(unparsed, [])
        return servers

    def test_connected(self):
        self.assertEqual(self.parse_one("github connected"), {"github": "connected"})

    def test_needs_authentication(self):
        self.assertEqual(self.parse_one("atlassian needs authentication"), {"atlassian": "needs-auth"})

    def test_needs_auth(self):
        self.assertEqual(self.parse_one("atlassian needs auth"), {"atlassian": "needs-auth"})

    def test_failed(self):
        self.assertEqual(self.parse_one("github failed"), {"github": "failed"})

    def test_not_connected_is_failed(self):
        self.assertEqual(self.parse_one("github not connected"), {"github": "failed"})

    def test_disabled(self):
        self.assertEqual(self.parse_one("github disabled"), {"github": "disabled"})

    def test_ansi_coloured_line(self):
        line = "\x1b[32m✓\x1b[0m \x1b[1mgithub\x1b[0m \x1b[2mconnected\x1b[0m"
        self.assertEqual(self.parse_one(line), {"github": "connected"})

    def test_leading_check_and_cross_marks(self):
        servers, unparsed = qai.parse_mcp_list("✓ github connected\n✗ atlassian failed\n✔ jira connected\n✘ wiki failed")
        self.assertEqual(unparsed, [])
        self.assertEqual(servers, {"github": "connected", "atlassian": "failed", "jira": "connected", "wiki": "failed"})

    def test_marker_with_unknown_status_is_kept_as_unknown(self):
        self.assertEqual(self.parse_one("● github starting"), {"github": "unknown"})

    def test_box_drawing_prefix(self):
        self.assertEqual(self.parse_one("│  ● github connected"), {"github": "connected"})

    def test_blank_lines_are_ignored(self):
        servers, unparsed = qai.parse_mcp_list("\n   \ngithub connected\n\n")
        self.assertEqual((servers, unparsed), ({"github": "connected"}, []))

    def test_garbage_line_is_unparsed(self):
        servers, unparsed = qai.parse_mcp_list("%%% ???\ngithub connected")
        self.assertEqual(servers, {"github": "connected"})
        self.assertEqual(unparsed, ["%%% ???"])

    def test_skips_apply_after_box_and_marker_characters(self):
        text = "\u250c  MCP Servers\n\u2502      https://x/mcp\ngithub connected\n\u2514  2 server(s)"
        self.assertEqual(qai.parse_mcp_list(text), ({"github": "connected"}, []))

    def test_header_is_skipped(self):
        for header in ("MCP Servers", "mcp server:", "MCP SERVERS:"):
            self.assertEqual(qai.parse_mcp_list(header), ({}, []), header)

    def test_empty_input(self):
        self.assertEqual(qai.parse_mcp_list(""), ({}, []))
        self.assertEqual(qai.parse_mcp_list(None), ({}, []))

    def test_real_opencode_2_7_output(self):
        text = "\u2713 atlassian  connected\n\u2713 github     connected\n"
        self.assertEqual(qai.parse_mcp_list(text), ({"atlassian": "connected", "github": "connected"}, []))

    def test_double_marker(self):
        self.assertEqual(self.parse_one("\u25cf  \u2713 github connected"), {"github": "connected"})

    def test_count_footer_is_skipped(self):
        servers, unparsed = qai.parse_mcp_list("github connected\n2 server(s)\n1 server\n3 servers")
        self.assertEqual((servers, unparsed), ({"github": "connected"}, []))

    def test_url_only_line_is_skipped(self):
        servers, unparsed = qai.parse_mcp_list("github connected\n   https://api.example.com/mcp  ")
        self.assertEqual((servers, unparsed), ({"github": "connected"}, []))

    def test_box_drawing_only_line_is_skipped(self):
        servers, unparsed = qai.parse_mcp_list("\u250c\u2500\u2500\u2500\n\u2502\ngithub connected\n\u2514\u2500\u2500")
        self.assertEqual((servers, unparsed), ({"github": "connected"}, []))


class FakeProc:
    """A Popen stand-in whose first communicate() times out."""
    pid = 424242
    returncode = -9

    def __init__(self):
        self.calls = 0

    def communicate(self, timeout=None):
        self.calls += 1
        if self.calls == 1:
            raise subprocess.TimeoutExpired("cmd", timeout)
        return "", ""

    def kill(self):
        pass


class RunBoundedTest(unittest.TestCase):
    def test_timeout_kills_group_and_returns_marker(self):
        proc = FakeProc()
        with mock.patch.object(qai.subprocess, "Popen", return_value=proc) as popen, \
                mock.patch.object(qai.os, "killpg", create=True) as killpg:
            result = qai.run_bounded(["slow"], 1)
        self.assertIs(result, qai.BOUNDED_TIMEOUT)
        killpg.assert_called_once()
        self.assertEqual(killpg.call_args.args[0], proc.pid)
        self.assertTrue(popen.call_args.kwargs["start_new_session"])
        self.assertIs(popen.call_args.kwargs["stdin"], subprocess.DEVNULL)

    def test_completed_process_is_returned(self):
        result = qai.run_bounded([sys.executable, "-c", "print('hi')"], 10)
        self.assertEqual((result.returncode, result.stdout.strip()), (0, "hi"))


class ToolVersionTest(unittest.TestCase):
    def version(self, stdout, returncode=0):
        completed = subprocess.CompletedProcess(["t"], returncode, stdout=stdout, stderr="")
        with mock.patch.object(qai, "run_bounded", return_value=completed):
            return qai.tool_version("/usr/bin/t")

    def test_ansi_and_control_characters_are_stripped(self):
        self.assertEqual(self.version("\x1b[1mtool\x1b[0m 1.2\x07\x08\nsecond line"), ("tool 1.2", None))

    def test_capped_at_120_characters(self):
        version, _ = self.version("v" * 500)
        self.assertEqual(len(version), 120)

    def test_timeout(self):
        with mock.patch.object(qai, "run_bounded", return_value=qai.BOUNDED_TIMEOUT):
            self.assertEqual(qai.tool_version("/usr/bin/t"), (None, "timed out after 5s"))


class OpencodeMcpListTest(unittest.TestCase):
    def run_list(self, result):
        with mock.patch.object(qai, "which", return_value="/usr/bin/opencode"), \
                mock.patch.object(qai, "run_bounded", return_value=result) as run:
            value = qai.opencode_mcp_list()
        self.assertEqual(run.call_args.args[0], ["/usr/bin/opencode", "mcp", "list"])
        return value

    def test_non_zero_exit(self):
        result = subprocess.CompletedProcess(["opencode"], 2, stdout="x", stderr="boom")
        self.assertEqual(self.run_list(result), (None, "exited with code 2"))

    def test_timeout(self):
        self.assertEqual(self.run_list(qai.BOUNDED_TIMEOUT), (None, "timed out after 30s"))

    def test_success(self):
        result = subprocess.CompletedProcess(["opencode"], 0, stdout="github connected\n", stderr="")
        self.assertEqual(self.run_list(result), ("github connected\n", None))


EMPTY_WORKSPACE = {"speckit": None, "workspace": None, "paths": {}, "react_paths": {}}


class DoctorOnlineTest(unittest.TestCase):
    def run_online(self, mcp_text="github connected\natlassian connected", mcp_error=None, gh="ok", targets=(),
                   reach=None, expected=("github", "atlassian")):
        problems, warnings, notes = [], [], []
        def problem(code, message, fix):
            problems.append(qai.finding(code, message, fix))
        def warn(code, message, fix):
            warnings.append(qai.finding(code, message, fix))
        patches = [
            mock.patch.object(qai, "hub_config", return_value={"mcp_servers": list(expected)}),
            mock.patch.object(qai, "opencode_mcp_list", return_value=(mcp_text, mcp_error)),
            mock.patch.object(qai, "repo_access_targets", return_value=list(targets)),
            mock.patch.object(qai, "origin_slug", return_value="acme/svc"),
            mock.patch.object(qai, "origin_reachable", return_value=reach),
        ]
        if gh is not None:
            patches.append(mock.patch.object(qai, "gh_auth_state", return_value=gh))
        with contextlib.ExitStack() as stack:
            for patch in patches:
                stack.enter_context(patch)
            mcp, gh_auth, repos = qai.doctor_online(EMPTY_WORKSPACE, problem, warn, notes.append)
        return SimpleNamespace(problems=problems, warnings=warnings, notes=notes, mcp=mcp, gh_auth=gh_auth, repos=repos,
                               problem_codes=[p["code"] for p in problems], warning_codes=[w["code"] for w in warnings])

    def test_all_connected_is_clean(self):
        r = self.run_online()
        self.assertEqual((r.problems, r.warnings), ([], []))
        self.assertEqual(r.mcp, [{"name": "github", "expected": True, "status": "connected"},
                                 {"name": "atlassian", "expected": True, "status": "connected"}])

    def test_expected_server_missing(self):
        r = self.run_online(mcp_text="github connected")
        self.assertEqual(r.problem_codes, ["mcp-server-missing"])
        self.assertIn("atlassian", r.problems[0]["message"])

    def test_needs_auth(self):
        r = self.run_online(mcp_text="github connected\natlassian needs authentication")
        self.assertEqual(r.problem_codes, ["mcp-server-needs-auth"])

    def test_failed(self):
        r = self.run_online(mcp_text="github failed\natlassian connected")
        self.assertEqual(r.problem_codes, ["mcp-server-not-connected"])
        self.assertEqual(r.problems[0]["fix"],
                         "run /mcps in the OpenCode TUI to check github (see docs/connecting-services.md)")

    def test_disabled_fix_points_at_global_config(self):
        r = self.run_online(mcp_text="github disabled\natlassian connected")
        self.assertEqual(r.problem_codes, ["mcp-server-not-connected"])
        self.assertEqual(r.problems[0]["message"], "mcp github: disabled")
        self.assertEqual(r.problems[0]["fix"],
                         'set "enabled": true (or remove "enabled": false) for github in your global OpenCode config '
                         "(~/.config/opencode/opencode.jsonc), then re-run `bin/qai doctor --online`")

    def test_unexpected_server_is_reported_but_not_a_problem(self):
        r = self.run_online(mcp_text="github connected\natlassian connected\nextra failed")
        self.assertEqual(r.problems, [])
        self.assertIn({"name": "extra", "expected": False, "status": "failed"}, r.mcp)

    def test_unparsed_line_is_a_warning_and_never_shown(self):
        r = self.run_online(mcp_text="github connected\natlassian connected\nsee https://example.com/x for help")
        self.assertEqual(r.problems, [])
        self.assertEqual(r.warning_codes, ["mcp-output-unparsed"])
        self.assertNotIn("https://", r.warnings[0]["message"])
        line = "see https://example.com/x for help"
        self.assertEqual(r.warnings[0]["message"], f"could not parse `opencode mcp list` line 3 ({len(line)} chars)")
        self.assertEqual(r.warnings[0]["fix"], "report it to the quest-dev-hub maintainers with your opencode version")

    def test_unparsed_message_never_echoes_the_line(self):
        r = self.run_online(mcp_text="secret-token-abc123\ngithub connected\natlassian connected")
        self.assertEqual(r.warning_codes, ["mcp-output-unparsed"])
        self.assertNotIn("secret", r.warnings[0]["message"])
        self.assertEqual(r.warnings[0]["message"], "could not parse `opencode mcp list` line 1 (19 chars)")

    def test_mcp_list_failure(self):
        r = self.run_online(mcp_text=None, mcp_error="exited with code 1")
        self.assertEqual(r.problem_codes, ["mcp-list-failed"])
        self.assertEqual([m["status"] for m in r.mcp], [None, None])

    def test_gh_not_authenticated_is_a_warning_only(self):
        r = self.run_online(gh="failed")
        self.assertEqual(r.problems, [])
        self.assertEqual(r.warning_codes, ["gh-not-authenticated"])
        self.assertEqual(r.gh_auth, "failed")

    def test_gh_auth_status_non_zero_is_failed(self):
        completed = subprocess.CompletedProcess(["gh"], 1, stdout="", stderr="not logged in")
        with mock.patch.object(qai, "which", return_value="/usr/bin/gh"), \
                mock.patch.object(qai, "run_bounded", return_value=completed) as run:
            self.assertEqual(qai.gh_auth_state(), "failed")
        self.assertEqual(run.call_args.args[0], ["/usr/bin/gh", "auth", "status"])

    def test_gh_auth_status_timeout_is_failed(self):
        with mock.patch.object(qai, "which", return_value="/usr/bin/gh"), \
                mock.patch.object(qai, "run_bounded", return_value=qai.BOUNDED_TIMEOUT):
            self.assertEqual(qai.gh_auth_state(), "failed")

    def test_gh_missing_is_skipped(self):
        with mock.patch.object(qai, "which", return_value=None):
            r = self.run_online(gh=None)
        self.assertEqual(r.gh_auth, "skipped")
        self.assertEqual((r.problems, r.warnings), ([], []))

    def test_unreachable_origin_has_no_url(self):
        r = self.run_online(targets=[("svc", Path("/nonexistent/svc"))], reach="failed")
        self.assertEqual(r.problem_codes, ["repo-access-failed"])
        message = r.problems[0]["message"]
        self.assertIn("acme/svc", message)
        self.assertNotRegex(message, r"://|git@|\.git\b")
        self.assertEqual(r.repos, [{"alias": "svc", "slug": "acme/svc", "ok": False, "error": "failed"}])

    def test_reachable_origin(self):
        r = self.run_online(targets=[("svc", Path("/nonexistent/svc"))], reach=None)
        self.assertEqual(r.problems, [])
        self.assertEqual(r.repos, [{"alias": "svc", "slug": "acme/svc", "ok": True, "error": None}])


class DoctorJsonTest(unittest.TestCase):
    """run_doctor(--json) against a temporary, fully mocked setup."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=TMP_ROOT)
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.workspace_file = root / "workspace.yaml"
        self.workspace_file.write_text("paths: {}\n", encoding="utf-8")
        self.speckit = root / "speckit"
        (self.speckit / ".specify").mkdir(parents=True)
        (self.speckit / ".github" / "skills").mkdir(parents=True)
        self.generated = root / "opencode.jsonc"
        self.generated.write_text("// generated\n" + json.dumps({}, indent=2) + "\n", encoding="utf-8")
        self.home = root / "home"
        self.home.mkdir()

    def run_doctor(self, online=False, workspace=None, which=lambda tool: f"/usr/bin/{tool}", as_json=True,
                   mcp=("github connected", None)):
        workspace = workspace or dict(EMPTY_WORKSPACE, speckit=str(self.speckit))
        out = io.StringIO()
        with mock.patch.object(qai, "WORKSPACE", self.workspace_file), \
                mock.patch.object(qai, "GENERATED_CONFIG", self.generated), \
                mock.patch.object(qai, "load_entries", return_value={}), \
                mock.patch.object(qai, "load_workspace", return_value=workspace), \
                mock.patch.object(qai, "hub_config", return_value={"mcp_servers": ["github"]}), \
                mock.patch.object(qai, "render_opencode_config", return_value={}), \
                mock.patch.object(qai, "origin_slug", return_value=None), \
                mock.patch.object(qai, "origin_reachable", return_value=None), \
                mock.patch.object(qai, "which", side_effect=which), \
                mock.patch.object(qai, "tool_version", return_value=("tool 1.0", None)), \
                mock.patch.object(qai, "opencode_mcp_list", return_value=mcp), \
                mock.patch.object(qai, "gh_auth_state", return_value="ok"), \
                mock.patch.object(qai.Path, "home", return_value=self.home), \
                contextlib.redirect_stdout(out):
            code = qai.run_doctor(SimpleNamespace(json=as_json, online=online))
        return code, out.getvalue()

    def assert_schema(self, report):
        self.assertIsInstance(report["ok"], bool)
        self.assertIsInstance(report["problems"], list)
        self.assertIsInstance(report["warnings"], list)
        self.assertIsInstance(report["toolchain"], list)
        self.assertIsInstance(report["timesheet_profile"], bool)
        for item in report["problems"] + report["warnings"]:
            self.assertEqual(set(item), {"code", "message", "fix"})
            self.assertIn(item["code"], qai.DOCTOR_CODES)
        self.assertEqual([t["name"] for t in report["toolchain"]], [t[0] for t in qai.TOOLCHAIN])
        for tool in report["toolchain"]:
            self.assertEqual(set(tool), {"name", "required", "found", "version"})
            self.assertIsInstance(tool["required"], bool)
            self.assertIsInstance(tool["found"], bool)

    def test_offline_clean(self):
        code, stdout = self.run_doctor()
        report = json.loads(stdout)  # stdout is only JSON
        self.assertEqual(set(report), {"ok", "problems", "warnings", "toolchain", "mcp", "repo_access", "timesheet_profile"})
        self.assert_schema(report)
        self.assertIsNone(report["mcp"])
        self.assertIsNone(report["repo_access"])
        self.assertNotIn("gh_auth", report)
        self.assertEqual(report["problems"], [])
        self.assertTrue(report["ok"])
        self.assertFalse(report["timesheet_profile"])
        self.assertEqual(code, 0)

    def test_online_adds_connections(self):
        code, stdout = self.run_doctor(online=True)
        report = json.loads(stdout)
        self.assert_schema(report)
        self.assertEqual(report["gh_auth"], "ok")
        self.assertEqual(report["mcp"], [{"name": "github", "expected": True, "status": "connected"}])
        # The temporary speckit checkout exists on disk, so it is the one repo_access target.
        self.assertEqual(report["repo_access"], [{"alias": "quest-ai-speckit", "slug": None, "ok": True, "error": None}])
        self.assertEqual(code, 0)

    def test_problem_gives_exit_1(self):
        self.workspace_file.unlink()
        code, stdout = self.run_doctor()
        report = json.loads(stdout)
        self.assert_schema(report)
        self.assertFalse(report["ok"])
        self.assertIn("workspace-missing", [p["code"] for p in report["problems"]])
        self.assertEqual(code, 1)

    def test_warnings_only_give_exit_0(self):
        code, stdout = self.run_doctor(which=lambda tool: None if tool in ("trivy", "python") else f"/usr/bin/{tool}")
        report = json.loads(stdout)
        self.assertEqual(report["problems"], [])
        self.assertEqual(sorted(w["code"] for w in report["warnings"]), ["python-missing", "tool-optional-missing"])
        self.assertEqual(code, 0)

    def test_python_missing_fix_text(self):
        _, stdout = self.run_doctor(which=lambda tool: None if tool == "python" else f"/usr/bin/{tool}")
        found = [w for w in json.loads(stdout)["warnings"] if w["code"] == "python-missing"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["message"],
                         "`python` command not found; tools that call it need python3 or python-is-python3 (see docs)")
        self.assertEqual(found[0]["fix"], "install python-is-python3, or run `ln -s /usr/bin/python3 ~/.local/bin/python` "
                                          "(~/.local/bin must be on PATH)")

    def test_online_json_when_mcp_list_fails(self):
        code, stdout = self.run_doctor(online=True, mcp=(None, "timed out after 30s"))
        report = json.loads(stdout)  # stdout is only JSON, even on failure
        self.assert_schema(report)
        self.assertEqual([p["code"] for p in report["problems"]], ["mcp-list-failed"])
        self.assertEqual(report["mcp"], [{"name": "github", "expected": True, "status": None}])
        self.assertFalse(report["ok"])
        self.assertEqual(code, 1)

    def human_lines(self, code, stdout):
        lines = stdout.splitlines()
        self.assertTrue(lines[0].endswith(": not registered (optional until you work on the React apps)"), lines[0])
        tools = [f"  {name}: tool 1.0" for name, _, _ in qai.TOOLCHAIN]
        self.assertEqual(lines[1:-1], ["toolchain:", *tools,
                                       "timesheet profile: not set up (optional; run /setup timesheets)"])
        return lines[-1]

    def test_human_output_healthy(self):
        code, stdout = self.run_doctor(as_json=False)
        self.assertEqual(self.human_lines(code, stdout), "no problems found")
        self.assertEqual(code, 0)

    def test_human_output_with_a_problem(self):
        self.workspace_file.unlink()
        code, stdout = self.run_doctor(as_json=False)
        self.assertEqual(self.human_lines(code, stdout), "problem: local/workspace.yaml missing; run `bin/qai init`")
        self.assertNotIn("no problems found", stdout)
        self.assertEqual(code, 1)

    def test_missing_required_tool_is_a_problem(self):
        code, stdout = self.run_doctor(which=lambda tool: None if tool == "git" else f"/usr/bin/{tool}")
        report = json.loads(stdout)
        self.assertEqual([p["code"] for p in report["problems"]], ["tool-missing"])
        self.assertEqual(code, 1)


GIT_TEST_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}


def git(cwd, *args):
    """Run git for test setup: no global or system config, fixed identity, main as default branch."""
    env = dict(os.environ, **GIT_TEST_ENV, GIT_TERMINAL_PROMPT="0")
    command = ["git", "-c", "user.name=qai-test", "-c", "user.email=qai-test@example.invalid",
               "-c", "init.defaultBranch=main", "-c", "commit.gpgsign=false", *args]
    return subprocess.run(command, cwd=str(cwd), env=env, check=True, capture_output=True, text=True,
                          stdin=subprocess.DEVNULL).stdout


def env_without(*names, **extra):
    """A copy of os.environ minus `names`, plus the test git config and `extra`; for patch.dict(..., clear=True)."""
    env = {k: v for k, v in os.environ.items() if k not in names}
    env.update(GIT_TEST_ENV, **extra)
    return env


class GitEnvTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=TMP_ROOT)
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")

    def context(self, *remove, **extra):
        with mock.patch.dict(os.environ, env_without(*remove, **extra), clear=True):
            return qai.git_context()

    def test_no_prompt_variables_are_set(self):
        env, args = self.context("GIT_SSH_COMMAND", "GIT_SSH")
        for key, value in {"GIT_TERMINAL_PROMPT": "0", "SSH_ASKPASS_REQUIRE": "never", "GCM_INTERACTIVE": "never",
                           "GIT_OPTIONAL_LOCKS": "0"}.items():
            self.assertEqual(env[key], value, key)
        self.assertEqual(env["GIT_SSH_COMMAND"], "ssh -o BatchMode=yes -o ConnectTimeout=10")
        self.assertEqual(args, qai.GIT_SAFE_ARGS)

    def test_askpass_variables_are_removed(self):
        with mock.patch.dict(os.environ, env_without(GIT_ASKPASS="/usr/bin/ksshaskpass", SSH_ASKPASS="/usr/bin/x"),
                             clear=True):
            env = qai.git_env()
        self.assertNotIn("GIT_ASKPASS", env)
        self.assertNotIn("SSH_ASKPASS", env)
        self.assertEqual(env["SSH_ASKPASS_REQUIRE"], "never")

    def test_existing_git_ssh_command_is_respected(self):
        env, args = self.context("GIT_SSH", GIT_SSH_COMMAND="ssh -i mykey")
        self.assertEqual(env["GIT_SSH_COMMAND"], "ssh -i mykey")
        self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
        self.assertEqual(args, qai.GIT_SAFE_ARGS)

    def test_existing_git_ssh_is_respected(self):
        env, args = self.context("GIT_SSH_COMMAND", GIT_SSH="/usr/bin/plink")
        self.assertNotIn("GIT_SSH_COMMAND", env)
        self.assertEqual(env["GIT_SSH"], "/usr/bin/plink")
        self.assertEqual(args, qai.GIT_SAFE_ARGS)

    def test_repo_local_core_ssh_command_is_never_used(self):
        git(self.repo, "config", "core.sshCommand", "touch /tmp/opencode/pwned")
        with mock.patch.dict(os.environ, env_without("GIT_SSH_COMMAND", "GIT_SSH"), clear=True), \
                contextlib.chdir(self.repo) if hasattr(contextlib, "chdir") else contextlib.nullcontext():
            env, args = qai.git_context()
        # GIT_SSH_COMMAND takes precedence over any repo-local core.sshCommand.
        self.assertEqual(env["GIT_SSH_COMMAND"], "ssh -o BatchMode=yes -o ConnectTimeout=10")
        self.assertNotIn("pwned", " ".join(args))

    def test_global_core_ssh_command_overrides_repo_local(self):
        git(self.repo, "config", "core.sshCommand", "ssh -i repokey")
        global_config = Path(self.tmp.name) / "gitconfig"
        global_config.write_text("[core]\n\tsshCommand = ssh -i userkey\n", encoding="utf-8")
        env, args = self.context("GIT_SSH_COMMAND", "GIT_SSH", GIT_CONFIG_GLOBAL=str(global_config))
        self.assertNotIn("GIT_SSH_COMMAND", env)
        self.assertEqual(args, qai.GIT_SAFE_ARGS + ("-c", "core.sshCommand=ssh -i userkey"))


class RunBoundedProcessGroupTest(unittest.TestCase):
    def test_timeout_kills_the_whole_process_group(self):
        import time
        started = time.monotonic()
        out = qai.run_bounded(["sh", "-c", "sleep 30 & sleep 30"], 1)
        self.assertIs(out, qai.BOUNDED_TIMEOUT)
        self.assertLess(time.monotonic() - started, 5)


class CheckoutStatusTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=TMP_ROOT)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        env_patch = mock.patch.dict(os.environ, GIT_TEST_ENV)
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def make_repo(self, name="work", with_origin=True):
        repo = self.root / name
        repo.mkdir()
        git(repo, "init", "-q")
        (repo / "README").write_text("one\n", encoding="utf-8")
        git(repo, "add", "README")
        git(repo, "commit", "-q", "-m", "first")
        if with_origin:
            bare = self.root / "origin.git"
            git(self.root, "init", "-q", "--bare", str(bare))
            git(repo, "remote", "add", "origin", str(bare))
            git(repo, "push", "-q", "-u", "origin", "main")
        return repo

    def commit(self, repo, text):
        (repo / "README").write_text(text, encoding="utf-8")
        git(repo, "commit", "-q", "-am", text.strip())

    def status(self, path, fetch=False):
        return qai.checkout_status("svc", "svc", None, True, path, fetch=fetch)

    def test_no_upstream(self):
        row = self.status(self.make_repo(with_origin=False))
        self.assertTrue(row["exists"])
        self.assertEqual(row["branch"], "main")
        self.assertIs(row["upstream"], False)
        self.assertIsNone(row["ahead"])
        self.assertIsNone(row["behind"])
        self.assertEqual(row["_unknown"], set())

    def test_clean_with_upstream(self):
        row = self.status(self.make_repo())
        self.assertIs(row["upstream"], True)
        self.assertEqual((row["ahead"], row["behind"], row["changes"]), (0, 0, 0))
        self.assertFalse(row["detached"])

    def test_ahead_and_behind(self):
        repo = self.make_repo()
        other = self.root / "other"
        git(self.root, "clone", "-q", str(self.root / "origin.git"), str(other))
        self.commit(other, "from other\n")
        git(other, "push", "-q")
        self.commit(repo, "local\n")
        git(repo, "fetch", "-q")
        row = self.status(repo)
        self.assertEqual((row["ahead"], row["behind"]), (1, 1))
        self.assertIsInstance(row["last_fetch_seconds"], int)
        self.assertGreaterEqual(row["last_fetch_seconds"], 0)

    def test_fetch_option_against_local_origin(self):
        # Network calls allow only https and ssh; the test origin is a local path, so allow the file transport here.
        allow_file = qai.GIT_NET_ARGS + ("-c", "protocol.file.allow=always")
        with mock.patch.object(qai, "GIT_NET_ARGS", allow_file):
            row = self.status(self.make_repo(), fetch=True)
        self.assertEqual(row["fetch"], "ok")
        self.assertIsInstance(row["last_fetch_seconds"], int)

    def test_uncommitted_and_untracked_changes(self):
        repo = self.make_repo()
        (repo / "README").write_text("changed\n", encoding="utf-8")
        (repo / "new.txt").write_text("new\n", encoding="utf-8")
        self.assertEqual(self.status(repo)["changes"], 2)

    def test_status_does_not_take_the_index_lock(self):
        repo = self.make_repo()
        with mock.patch.object(qai, "git_run", wraps=qai.git_run) as run:
            self.status(repo)
        status_calls = [c.args[1:] for c in run.call_args_list if "status" in c.args[1:]]
        self.assertEqual(status_calls, [("--no-optional-locks", "status", "--porcelain")])

    def test_repo_local_fsmonitor_is_not_run(self):
        repo = self.make_repo(with_origin=False)
        marker = self.root / "fsmonitor-ran"
        hook = self.root / "fsmonitor.sh"
        hook.write_text(f"#!/bin/sh\ntouch '{marker}'\n", encoding="utf-8")
        hook.chmod(0o755)
        git(repo, "config", "core.fsmonitor", str(hook))
        git(repo, "status", "--porcelain")  # sanity check: plain git does run it
        self.assertTrue(marker.exists(), "fsmonitor hook did not run under plain git; the test proves nothing")
        marker.unlink()
        row = self.status(repo)
        self.assertEqual(row["changes"], 0)
        self.assertFalse(marker.exists())

    def test_one_git_context_per_checkout(self):
        with mock.patch.object(qai, "git_context", wraps=qai.git_context) as context:
            self.status(self.make_repo(), fetch=False)
        self.assertEqual(context.call_count, 1)

    def test_detached_head(self):
        repo = self.make_repo()
        git(repo, "checkout", "-q", "--detach")
        row = self.status(repo)
        self.assertTrue(row["detached"])
        self.assertIsNone(row["branch"])
        self.assertNotIn("branch", row["_unknown"])

    def test_missing_path(self):
        row = self.status(self.root / "does-not-exist")
        self.assertFalse(row["exists"])
        for key in ("branch", "changes", "ahead", "behind", "upstream", "last_fetch_seconds", "fetch"):
            self.assertIsNone(row[key], key)

    def test_never_fetched(self):
        row = self.status(self.make_repo())
        self.assertIsNone(row["last_fetch_seconds"])
        self.assertNotIn("last_fetch", row["_unknown"])

    def test_not_a_git_repo(self):
        plain = self.root / "plain"
        plain.mkdir()
        row = self.status(plain)
        self.assertTrue(row["exists"])
        self.assertEqual(row["_unknown"], {"branch", "changes", "upstream", "last_fetch"})


class HubPathSafetyTest(unittest.TestCase):
    def test_glob_characters_in_hub_path_are_refused(self):
        for bad in ("/home/a*b/hub", "/home/a?b/hub", "/home/[x]/hub"):
            with mock.patch.object(qai, "HUB", Path(bad)), \
                    mock.patch.object(qai, "load_entries", side_effect=AssertionError("must stop before reading")):
                with self.assertRaises(SystemExit) as raised:
                    qai.run_sync()
            self.assertIn("glob characters, whitespace or shell metacharacters", str(raised.exception))

    def test_space_and_dollar_in_hub_path_are_refused(self):
        for bad in ("/home/a b/hub", "/home/a$b/hub"):
            with self.assertRaises(SystemExit) as raised:
                qai.check_hub_path(Path(bad))
            self.assertEqual(str(raised.exception),
                             f"refusing to sync: the quest-dev-hub path {bad} contains characters that would make the "
                             "generated permission rules unsafe (glob characters, whitespace or shell metacharacters); "
                             "move or clone it to a plain path")

    def test_unsafe_registered_paths_are_refused(self):
        for bad in ("/home/a b/svc", "/home/a$b/svc", "/home/a\nb/svc", "/home/a;b/svc", "/home/a`b/svc"):
            with self.assertRaises(SystemExit, msg=repr(bad)):
                qai.check_target(bad)

    def test_plain_hub_path_is_accepted(self):
        self.assertIsNone(qai.check_hub_path(Path("/home/dev/code/quest-dev-hub")))


class RenderOpencodeConfigTest(unittest.TestCase):
    def test_shell_allows_are_exact(self):
        hub = Path("/opt/hub")
        with mock.patch.object(qai, "HUB", hub), mock.patch.object(qai, "hub_config", return_value={}):
            config = qai.render_opencode_config({}, EMPTY_WORKSPACE)
        shell = [p["resource"] for p in config["permissions"] if p["action"] == "shell"]
        self.assertEqual(shell, [
            f"{hub}/bin/qai list", f"{hub}/bin/qai doctor", f"{hub}/bin/qai scope show *",
            f"{hub}/bin/qai list --json", f"{hub}/bin/qai doctor --json",
            f"{hub}/bin/qai status", f"{hub}/bin/qai status --json",
            f"python {hub}/.agentic/bin/verify-definitions.py *", f"python3 {hub}/.agentic/bin/verify-definitions.py *",
        ])
        banned = {"--online", "--fetch", "sync", "init", "set-path", "remove"}
        for resource in shell:
            # Whole tokens: "verify-definitions" legitimately contains the substring "init".
            self.assertEqual(set(resource.split()) & banned, set(), resource)

    def render_with_hub(self, committed, read_only=()):
        with tempfile.TemporaryDirectory(dir=TMP_ROOT) as tmp:
            hub = Path(tmp)
            (hub / "opencode.jsonc").write_text(committed, encoding="utf-8")
            with mock.patch.object(qai, "HUB", hub), \
                    mock.patch.object(qai, "hub_config", return_value={"read_only_agents": list(read_only)}):
                return hub, qai.render_opencode_config({}, EMPTY_WORKSPACE)

    def expected_setup(self, hub):
        allows = ["list", "list --json", "doctor", "doctor --json", "doctor --online", "doctor --online --json",
                  "sync", "status", "status --json", "status --fetch", "status --fetch --json"]
        return ([{"action": "shell", "resource": f"{hub}/bin/qai {c}", "effect": "allow"} for c in allows]
                + [{"action": "shell", "resource": f"{hub}/bin/qai {c}", "effect": "ask"}
                   for c in ("init *", "set-path *", "remove *")])

    def test_setup_rules_are_absolute_and_exact(self):
        hub, config = self.render_with_hub('{ "agents": { "setup": { } } }')
        self.assertEqual(config["agents"]["setup"]["permissions"], self.expected_setup(hub))

    def test_no_setup_rules_when_setup_is_undefined(self):
        _, config = self.render_with_hub("{}")
        self.assertNotIn("setup", config["agents"])

    def test_setup_rules_merge_with_read_only_rules(self):
        workspace = dict(EMPTY_WORKSPACE, speckit="/opt/speckit")
        with tempfile.TemporaryDirectory(dir=TMP_ROOT) as tmp:
            hub = Path(tmp)
            (hub / "opencode.jsonc").write_text('{ "agents": { "setup": { } } }', encoding="utf-8")
            with mock.patch.object(qai, "HUB", hub), \
                    mock.patch.object(qai, "hub_config", return_value={"read_only_agents": ["setup"]}):
                config = qai.render_opencode_config({}, workspace)
        external = {"action": "external_directory", "resource": "/opt/speckit/*", "effect": "allow"}
        self.assertEqual(config["agents"]["setup"]["permissions"], [external] + self.expected_setup(hub))

    def test_no_relative_qai_resource_in_generated_config(self):
        _, config = self.render_with_hub('{ "agents": { "setup": { } } }', read_only=["setup"])
        rules = list(config["permissions"])
        for agent in config["agents"].values():
            rules += agent.get("permissions", [])
        for rule in rules:
            self.assertFalse(rule["resource"].startswith("bin/qai"), rule)


def strip_jsonc_comments(text: str) -> str:
    """Remove // line comments, leaving // inside strings untouched."""
    out, i, in_string = [], 0, False
    while i < len(text):
        char = text[i]
        if in_string:
            out.append(char)
            if char == "\\" and i + 1 < len(text):
                out.append(text[i + 1])
                i += 1
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
            out.append(char)
        elif text.startswith("//", i):
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        else:
            out.append(char)
        i += 1
    return "".join(out)


class SetupAgentPermissionsTest(unittest.TestCase):
    def test_strip_jsonc_keeps_slashes_in_strings(self):
        parsed = json.loads(strip_jsonc_comments('{ "url": "https://x//y" } // note'))
        self.assertEqual(parsed, {"url": "https://x//y"})

    def test_committed_setup_rules_have_no_qai_shell_rule(self):
        config = json.loads(strip_jsonc_comments((HUB / "opencode.jsonc").read_text(encoding="utf-8")))
        rules = config["agents"]["setup"]["permissions"]
        self.assertEqual(rules[0], {"action": "*", "resource": "*", "effect": "deny"})
        for rule in rules:
            if rule["action"] == "shell":
                self.assertNotIn("bin/qai", rule["resource"], rule)

    def test_setup_frontmatter_has_no_permissions(self):
        text = (HUB / ".opencode" / "agents" / "setup.md").read_text(encoding="utf-8")
        match = re.match(r"---\n(.*?)\n---\n", text, re.S)
        self.assertIsNotNone(match)
        self.assertIsNone(re.search(r"^permissions\s*:", match.group(1), re.M))


class PrintListJsonTest(unittest.TestCase):
    def test_schema(self):
        catalog = {
            "api": {"kind": "service", "repo": "acme/api"},
            "spa": {"kind": "spa", "develop_in": "vue", "implementations": {
                "vue": {"repo": "acme/spa", "status": "active"}, "react": {"repo": "acme/spa-react", "status": "planned"}}},
        }
        out = io.StringIO()
        with tempfile.TemporaryDirectory(dir=TMP_ROOT) as tmp:
            workspace = dict(EMPTY_WORKSPACE, speckit=tmp, paths={"api": tmp, "spa": "/nonexistent/spa"}, react_paths={})
            with mock.patch.object(qai, "speckit_alias", return_value="quest-ai-speckit"), \
                    mock.patch.object(qai, "workspace_alias", return_value="quest-questdiy-workspace"), \
                    contextlib.redirect_stdout(out):
                code = qai.print_list_json(catalog, workspace)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue()), {
            "speckit": {"alias": "quest-ai-speckit", "path": tmp, "exists": True},
            "workspace": {"alias": "quest-questdiy-workspace", "path": None, "exists": False},
            "services": [
                {"name": "api", "kind": "service", "variant": None, "status": None, "develop_in": True,
                 "path": tmp, "exists": True},
                {"name": "spa", "kind": "spa", "variant": "vue", "status": "active", "develop_in": True,
                 "path": "/nonexistent/spa", "exists": False},
                {"name": "spa", "kind": "spa", "variant": "react", "status": "planned", "develop_in": False,
                 "path": None, "exists": False},
            ],
        })


def status_row(**changes):
    row = {"alias": "svc", "name": "svc", "variant": None, "develop_in": False, "path": "/x", "exists": True,
           "branch": "main", "detached": False, "changes": 0, "ahead": 1, "behind": 2, "upstream": True,
           "last_fetch_seconds": 120, "fetch": None, "_unknown": set()}
    row.update(changes)
    return row


class StatusCellsTest(unittest.TestCase):
    def test_normal_row(self):
        self.assertEqual(qai.status_cells(status_row()), ["svc", "", "main", "0", "1/2", "2m", ""])

    def test_missing(self):
        self.assertEqual(qai.status_cells(status_row(exists=False, path="/gone")),
                         ["svc", "", "MISSING /gone", "", "", "", ""])

    def test_unknown_cells_are_question_marks(self):
        row = status_row(changes=None, _unknown={"branch", "upstream", "last_fetch"})
        self.assertEqual(qai.status_cells(row), ["svc", "", "?", "?", "?", "?", ""])

    def test_develop_in_marker(self):
        self.assertEqual(qai.status_cells(status_row(variant="vue", develop_in=True))[1], "vue*")
        self.assertEqual(qai.status_cells(status_row(variant="react"))[1], "react")

    def test_no_upstream_and_never_fetched(self):
        cells = qai.status_cells(status_row(upstream=False, ahead=None, behind=None, last_fetch_seconds=None))
        self.assertEqual(cells[4:6], ["no upstream", "never"])

    def test_human_status_table(self):
        out = io.StringIO()
        with tempfile.NamedTemporaryFile(dir=TMP_ROOT) as workspace_file, \
                mock.patch.object(qai, "WORKSPACE", Path(workspace_file.name)), \
                mock.patch.object(qai, "load_entries", return_value={}), \
                mock.patch.object(qai, "load_workspace", return_value=EMPTY_WORKSPACE), \
                mock.patch.object(qai, "status_targets", return_value=[("a",), ("b",)]), \
                mock.patch.object(qai, "checkout_status", side_effect=[
                    status_row(alias="a", variant="vue", develop_in=True),
                    status_row(alias="b", exists=False, path="/gone")]), \
                contextlib.redirect_stdout(out):
            code = qai.run_status(SimpleNamespace(json=False, fetch=False))
        self.assertEqual(code, 0)
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[0].split(), ["ALIAS", "VARIANT", "BRANCH", "CHANGES", "AHEAD/BEHIND", "LAST", "FETCH", "NOTE"])
        self.assertEqual(lines[1].split(), ["a", "vue*", "main", "0", "1/2", "2m"])
        self.assertEqual(lines[2].split(), ["b", "MISSING", "/gone"])
        self.assertEqual(lines[3], "(* = the implementation to develop in)")


class FormatAgeTest(unittest.TestCase):
    def test_boundaries(self):
        cases = {0: "0s", 59: "59s", 60: "1m", 3599: "59m", 3600: "1h", 86399: "23h", 86400: "1d", 172800: "2d"}
        for seconds, expected in cases.items():
            self.assertEqual(qai.format_age(seconds), expected, seconds)


class RunStatusTest(unittest.TestCase):
    def run_status(self, as_json):
        out, err = io.StringIO(), io.StringIO()
        missing = Path(tempfile.gettempdir()) / "qai-test-no-such-dir" / "workspace.yaml"
        with mock.patch.object(qai, "WORKSPACE", missing), \
                mock.patch.object(qai, "load_entries", side_effect=AssertionError("catalog must not be read")), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = qai.run_status(SimpleNamespace(json=as_json, fetch=False))
        return code, out.getvalue(), err.getvalue()

    def test_workspace_missing_json(self):
        code, stdout, stderr = self.run_status(True)
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(stdout), {"checkouts": [], "error": "workspace-missing"})
        self.assertIn("bin/qai init", stderr)

    def test_workspace_missing_human(self):
        code, stdout, stderr = self.run_status(False)
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertIn("bin/qai init", stderr)


if __name__ == "__main__":
    unittest.main()
