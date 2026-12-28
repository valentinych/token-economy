"""Run with: python3 -m unittest discover -s tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "shared"
TRIM = SHARED / "skill" / "scripts" / "trim_log.py"
GUARD = SHARED / "hooks" / "guard_large_log.py"
INSTALL = ROOT / "install.py"


def run(script, *args, stdin=None, env=None):
    return subprocess.run([sys.executable, "-B", str(script), *args], input=stdin,
                          capture_output=True, text=True, env=env)


def temp_dir(case):
    folder = tempfile.TemporaryDirectory()
    case.addCleanup(folder.cleanup)
    return Path(folder.name)


class TrimLog(unittest.TestCase):
    def trim(self, lines):
        return run(TRIM, "-", stdin="\n".join(lines) + "\n").stdout

    def test_keeps_the_error_with_its_line_number(self):
        lines = [f"step {i}" for i in range(1000)]
        lines[500] = "error: missing module 'left-pad'"
        out = self.trim(lines)
        self.assertIn("501: error: missing module 'left-pad'", out)
        self.assertLess(len(out.splitlines()), 80)

    def test_repeated_error_does_not_hide_a_different_one(self):
        lines = [f"error: retry {i}" for i in range(900)]
        lines.insert(450, "fatal: disk is full")
        self.assertIn("fatal: disk is full", self.trim(lines))

    def test_keeps_a_whole_traceback(self):
        frames = [f'  File "a.py", line {i}, in f' for i in range(30)]
        lines = ["ok"] * 100 + ["Traceback (most recent call last):"] + frames + ["KeyError: 'id'"]
        self.assertIn("KeyError: 'id'", self.trim(lines + ["ok"] * 100))

    def test_log_without_errors_shows_the_tail(self):
        out = self.trim([f"line {i}" for i in range(500)])
        self.assertIn("No error pattern found", out)
        self.assertIn("500: line 499", out)


class Guard(unittest.TestCase):
    def setUp(self):
        self.dir = temp_dir(self)
        for name in ("build.log", "main.py"):
            (self.dir / name).write_text("x\n" * 2000)
        self.log = str(self.dir / "build.log")

    def reply(self, event):
        out = run(GUARD, stdin=json.dumps(event)).stdout.strip()
        return json.loads(out) if out else None

    def claude(self, tool, **tool_input):
        """Claude Code and Codex send the same shape and expect the same answer."""
        reply = self.reply({"hook_event_name": "PreToolUse", "tool_name": tool,
                            "tool_input": tool_input, "cwd": str(self.dir)})
        return bool(reply) and reply["hookSpecificOutput"]["permissionDecision"] == "deny"

    def test_claude_and_codex(self):
        self.assertTrue(self.claude("Read", file_path=self.log))
        self.assertTrue(self.claude("Bash", command="cat build.log"))
        self.assertTrue(self.claude("Bash", command="rtk read build.log"))
        self.assertFalse(self.claude("Read", file_path=self.log, limit=100))
        self.assertFalse(self.claude("Read", file_path=str(self.dir / "main.py")))
        self.assertFalse(self.claude("Bash", command="cat build.log | grep error"))

    def plain(self, event, denied):
        reply = self.reply(event)
        if denied:
            self.assertEqual(reply["decision"], "deny", event)
        else:
            self.assertEqual(reply, {}, event)

    def test_gemini_cli(self):
        def event(tool, **tool_input):
            return {"hook_event_name": "BeforeTool", "tool_name": tool,
                    "tool_input": tool_input, "cwd": str(self.dir)}

        self.plain(event("read_file", file_path=self.log), True)
        self.plain(event("run_shell_command", command="cat build.log"), True)
        self.plain(event("read_file", file_path=self.log, offset=10, limit=100), False)

    def test_antigravity(self):
        def event(tool, **args):
            return {"hookEventName": "PreToolUse", "toolCall": {"name": tool, "args": args},
                    "workspacePaths": [str(self.dir)]}

        self.plain(event("run_command", CommandLine="cat build.log"), True)
        self.plain(event("read_file", Path=self.log), True)
        self.plain(event("read_file", Path=self.log, StartLine=1, EndLine=80), False)

    def test_grok_build(self):
        def event(tool, **tool_input):
            return {"hookEventName": "pre_tool_use", "hook_event_name": "PreToolUse",
                    "toolName": tool, "toolInput": tool_input, "cwd": str(self.dir)}

        self.plain(event("run_terminal_command", command="cat build.log"), True)
        self.plain(event("read_file", target_file=self.log), True)
        self.plain(event("run_terminal_command", command="ls"), False)

    def test_broken_input_never_blocks(self):
        result = run(GUARD, stdin="not json")
        self.assertEqual((result.returncode, result.stdout), (0, ""))


class Install(unittest.TestCase):
    def setUp(self):
        self.home = temp_dir(self)
        self.env = {**os.environ, "HOME": str(self.home)}
        for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "GROK_HOME", "XDG_CONFIG_HOME"):
            self.env.pop(name, None)

    def install(self, *args):
        result = run(INSTALL, *args, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def put(self, name, text):
        path = self.home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def read(self, name):
        return (self.home / name).read_text()

    def exists(self, name):
        return (self.home / name).exists()

    def assertNothingChanges(self, *args):
        changes = [line for line in self.install(*args).splitlines()
                   if line.startswith(("create", "update"))]
        self.assertEqual(changes, [])

    def test_dry_run_writes_nothing(self):
        self.install("--dry-run", "--target", "all")
        self.assertEqual(list(self.home.iterdir()), [])

    def test_every_target_and_a_second_run(self):
        self.install("--target", "all")
        for name in (".claude/CLAUDE.md", ".claude/skills/token-economy/SKILL.md",
                     ".agents/skills/token-economy/SKILL.md", ".agents/hooks/guard_large_log.py",
                     ".codex/AGENTS.md", ".codex/agents/log-reader.toml", ".gemini/GEMINI.md",
                     ".gemini/agents/log-reader.md", ".gemini/config/agents/log-reader.md",
                     ".config/muse/agents/log-reader.md"):
            self.assertTrue(self.exists(name), name)
        # Grok Build and Muse Code pick the rules up from ~/.claude: no second copy.
        for name in (".grok/rules", ".grok/hooks", ".config/muse/AGENTS.md"):
            self.assertFalse(self.exists(name), name)
        for file in self.home.rglob("*"):
            if file.is_file() and file.suffix in (".md", ".json", ".toml"):
                self.assertNotIn("{trim}", file.read_text(), str(file))
        self.assertNothingChanges("--target", "all")

    def test_installed_hooks_run_and_point_at_the_log_filter(self):
        self.install("--target", "all")
        log = self.home / "build.log"
        log.write_text("x\n" * 2000)
        event = json.dumps({"tool_name": "Bash", "tool_input": {"command": f"cat {log}"}})
        commands = [
            json.loads(self.read(".claude/settings.json"))["hooks"]["PreToolUse"],
            json.loads(self.read(".codex/hooks.json"))["hooks"]["PreToolUse"],
            json.loads(self.read(".gemini/settings.json"))["hooks"]["BeforeTool"],
            json.loads(self.read(".gemini/config/hooks.json"))["token-economy"]["PreToolUse"],
        ]
        for entries in commands:
            command = entries[0]["hooks"][0]["command"]
            out = subprocess.run(command, shell=True, input=event, env=self.env,
                                 capture_output=True, text=True).stdout
            self.assertIn("trim_log.py", out, command)
            filter_path = out.split("Run: python3 ")[1].split()[0]
            self.assertTrue(Path(filter_path).is_file(), filter_path)

    def test_codex_reader_is_valid_toml(self):
        try:
            import tomllib
        except ImportError:
            self.skipTest("needs Python 3.11")
        self.install("--target", "codex")
        agent = tomllib.loads(self.read(".codex/agents/log-reader.toml"))
        self.assertEqual(agent["model"], "gpt-6-luna")
        self.assertIn("200 lines", agent["developer_instructions"])

    def test_keeps_existing_settings(self):
        self.put(".claude/settings.json", json.dumps(
            {"theme": "dark", "env": {"CLAUDE_CODE_AUTO_COMPACT_WINDOW": "300000"}}))
        self.put(".claude/CLAUDE.md", "# Mine\n")
        self.install()
        self.install()
        settings = json.loads(self.read(".claude/settings.json"))
        self.assertEqual(settings["theme"], "dark")
        self.assertEqual(settings["env"], {"CLAUDE_CODE_AUTO_COMPACT_WINDOW": "300000"})
        self.assertEqual(len(settings["hooks"]["PreToolUse"]), 1)
        self.assertTrue(self.read(".claude/CLAUDE.md").startswith("# Mine\n"))
        self.assertEqual(self.read(".claude/CLAUDE.md").count("token-economy:start"), 1)

    def test_leaves_a_hand_written_section_alone(self):
        self.put(".claude/CLAUDE.md", "## Token economy\n- mine\n")
        self.install()
        self.assertEqual(self.read(".claude/CLAUDE.md"), "## Token economy\n- mine\n")

    def test_grok_and_muse_get_their_own_files_without_claude(self):
        self.install("--target", "grok", "muse")
        for name in (".grok/rules/token-economy.md", ".grok/hooks/token-economy.json",
                     ".config/muse/AGENTS.md", ".agents/skills/token-economy/SKILL.md"):
            self.assertTrue(self.exists(name), name)
        self.assertFalse(self.exists(".claude"))
        self.assertNotIn("{trim}", (ROOT / "dist" / "grok-build-desktop-rules.md").read_text())
        self.assertNothingChanges("--target", "grok", "muse")

    def test_grok_gets_its_own_copy_when_claude_files_are_switched_off(self):
        self.install()
        self.put(".grok/config.toml", "[compat.claude]\nrules = false\n")
        self.install("--target", "grok")
        self.assertTrue(self.exists(".grok/rules/token-economy.md"))

    def test_codex_override_file_gets_the_rules_too(self):
        self.put(".codex/AGENTS.override.md", "# Temporary\n")
        self.install("--target", "codex")
        self.assertIn("token-economy:start", self.read(".codex/AGENTS.override.md"))
        self.assertIn("token-economy:start", self.read(".codex/AGENTS.md"))

    def test_gemini_does_not_load_the_rules_twice(self):
        self.put(".gemini/config/AGENTS.md", "## Token economy\n- mine\n")
        self.install("--target", "gemini")
        self.assertFalse(self.exists(".gemini/GEMINI.md"))

    def test_broken_config_stops_every_target(self):
        self.put(".codex/hooks.json", "{oops")
        result = run(INSTALL, "--target", "all", env=self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual([p.name for p in self.home.iterdir()], [".codex"])
        self.assertEqual(self.read(".codex/hooks.json"), "{oops")

    def test_project(self):
        repo = temp_dir(self)
        self.install("--project", str(repo))
        self.assertIn(".agents/skills/token-economy/scripts/trim_log.py", (repo / "AGENTS.md").read_text())
        self.assertTrue((repo / ".agents/skills/token-economy/scripts/trim_log.py").is_file())
        self.assertEqual(list(self.home.iterdir()), [])


class ChatApps(unittest.TestCase):
    def test_instructions_fit_the_smallest_limit(self):
        self.assertLessEqual(len((SHARED / "chat-instructions.md").read_text()), 1500)

    def test_skill_archive(self):
        result = run(INSTALL, "--target", "chat")
        self.assertEqual(result.returncode, 0, result.stderr)
        with zipfile.ZipFile(ROOT / "dist" / "token-economy-skill.zip") as archive:
            self.assertIn("scripts/trim_log.py", archive.namelist())
            header = archive.read("SKILL.md").decode().split("---")[1]
        self.assertIn("name: token-economy\n", header)
        self.assertLessEqual(len(header.split("description: ")[1].strip()), 1024)


if __name__ == "__main__":
    unittest.main()
