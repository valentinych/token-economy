#!/usr/bin/env python3
"""Deploy the token-economy setup to coding agents and prepare it for chat apps.

Safe to run again. Any file it changes is first copied to <name>.bak-<time>.
Nothing is written until every existing config file has been read successfully.
Where each tool looks for these files: docs/platforms.md.
"""
import argparse
import io
import json
import os
import shlex
import shutil
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHARED = ROOT / "shared"
SKILL = SHARED / "skill"
START, END = "<!-- token-economy:start -->", "<!-- token-economy:end -->"
STAMP = time.strftime("%Y%m%d-%H%M%S")
GUARD = "guard_large_log.py"
ZIP = ROOT / "dist" / "token-economy-skill.zip"
PASTE = ROOT / "dist" / "grok-build-desktop-rules.md"
READER = ("Reads long build, test and CI logs and returns the root cause. "
          "Use when a filtered log did not explain the failure.")
READER_FRONTMATTER = {
    "claude": "tools: Read, Grep, Glob\nmodel: haiku\n",
    "gemini-cli": ("kind: local\ntools:\n  - read_file\n  - grep_search\n"
                   "model: gemini-3.5-flash-lite\n"),
    "antigravity": ("tools:\n  - read_file\n  - run_command\nsubagent: true\nmainAgent: false\n"
                    "model: flash\ncommandExecutionPolicy: sandbox\n"),
    "muse": "model: muse-ember-1.1\n",
}


def home(*parts):
    return Path.home().joinpath(*parts)


def config_dir(variable, *default):
    return Path(os.environ[variable]).expanduser() if os.environ.get(variable) else home(*default)


def short(path):
    """The path as written into instructions, with ~ for the home directory."""
    try:
        return "~/" + path.relative_to(Path.home()).as_posix()
    except ValueError:
        return path.as_posix()


def rules(trim):
    return (SHARED / "rules.md").read_text(encoding="utf-8").replace("{trim}", trim).strip()


class Plan:
    """Collects every change first, so that a bad config file stops the run early."""

    def __init__(self):
        self.files, self.notes, self.hook_files = {}, [], set()

    def note(self, label, message):
        self.notes.append(f"{label:<10} {message}")

    def text(self, path):
        if path in self.files:
            return self.files[path].decode("utf-8")
        return path.read_text(encoding="utf-8") if path.is_file() else ""

    def has_rules(self, path):
        return "## token economy" in self.text(path).lower()

    def write(self, path, text):
        self.files[path] = text.encode("utf-8")

    def copy(self, source, target):
        self.files[target] = source.read_bytes()

    def block(self, path, trim):
        """Append or refresh the rules block. Leave a hand-written section alone."""
        text = self.text(path)
        if START in text and END in text:
            self.write(path, text.split(START, 1)[0] + rules(trim) + text.split(END, 1)[1])
        elif self.has_rules(path):
            self.note("skipped", f"{path}: it already has its own 'Token economy' section")
        else:
            self.write(path, (text.rstrip("\n") + "\n\n" if text.strip() else "") + rules(trim) + "\n")

    def json(self, path):
        try:
            data = json.loads(self.text(path) or "{}")
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        if not isinstance(data, dict):
            raise ValueError(f"{path}: not a JSON object")
        return data

    def write_json(self, path, data):
        self.write(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")

    def hook(self, path, event, matcher, command, group="hooks"):
        """Add the log guard to a JSON hook config, once."""
        self.hook_files.add(path)
        data = self.json(path)
        entries = data.setdefault(group, {}).setdefault(event, [])
        if any(GUARD in hook.get("command", "") for entry in entries for hook in entry.get("hooks", [])):
            return
        entries.append({"matcher": matcher, "hooks": [{"type": "command", "command": command}]})
        self.write_json(path, data)

    def apply(self, dry_run):
        for path, data in self.files.items():
            if path.is_file() and path.read_bytes() == data:
                print(f"unchanged  {path}")
                continue
            print(f"{'update' if path.exists() else 'create':<10} {path}")
            if dry_run:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists() and path.parent != ZIP.parent:
                shutil.copy2(path, f"{path}.bak-{STAMP}")
            path.write_bytes(data)
        for path in sorted(self.hook_files - self.files.keys()):
            print(f"unchanged  {path}")
        for note in self.notes:
            print(note)


def skill_files():
    return [f for f in sorted(SKILL.rglob("*")) if f.is_file() and "__pycache__" not in f.parts]


def add_skill(plan, base):
    """Copy the skill into <base>/skills and return the path of its log filter."""
    folder = base / "skills" / "token-economy"
    for file in skill_files():
        plan.copy(file, folder / file.relative_to(SKILL))
    return folder / "scripts" / "trim_log.py"


def add_guard(plan, base):
    """Copy the hook next to <base>/skills and return the command that runs it."""
    path = base / "hooks" / GUARD
    plan.copy(SHARED / "hooks" / GUARD, path)
    return f"python3 {shlex.quote(str(path))}"


def add_reader(plan, path, flavor):
    body = (SHARED / "log-reader.md").read_text(encoding="utf-8")
    plan.write(path, f"---\nname: log-reader\ndescription: {READER}\n"
                     f"{READER_FRONTMATTER[flavor]}---\n\n{body}")


def install_claude(plan, args):
    base = config_dir("CLAUDE_CONFIG_DIR", ".claude")
    trim = add_skill(plan, base)
    command = add_guard(plan, base)
    if base == home(".claude"):
        command = f'python3 "$HOME/.claude/hooks/{GUARD}"'
    add_reader(plan, base / "agents" / "log-reader.md", "claude")
    plan.block(base / "CLAUDE.md", short(trim))
    settings = base / "settings.json"
    plan.hook(settings, "PreToolUse", "Read|Bash", command)
    data = plan.json(settings)
    env = dict(data.get("env") or {})
    if not args.no_autocompact:
        env.setdefault("CLAUDE_CODE_AUTO_COMPACT_WINDOW", args.autocompact)
    if args.subagent_model:
        env["CLAUDE_CODE_SUBAGENT_MODEL"] = args.subagent_model
    if env != (data.get("env") or {}):
        data["env"] = env
        plan.write_json(settings, data)


def install_codex(plan, args):
    codex, agents = config_dir("CODEX_HOME", ".codex"), home(".agents")
    trim = short(add_skill(plan, agents))
    plan.block(codex / "AGENTS.md", trim)
    if plan.text(codex / "AGENTS.override.md").strip():  # Codex then reads only this one
        plan.block(codex / "AGENTS.override.md", trim)
    plan.hook(codex / "hooks.json", "PreToolUse", "Bash", add_guard(plan, agents))
    body = (SHARED / "log-reader.md").read_text(encoding="utf-8")
    plan.write(codex / "agents" / "log-reader.toml",
               f'name = "log-reader"\ndescription = "{READER}"\nmodel = "gpt-6-luna"\n'
               f"model_reasoning_effort = \"low\"\ndeveloper_instructions = '''\n{body}'''\n")
    plan.note("do this", "Codex: run /hooks once and trust the log guard, or Codex skips it")


def install_gemini(plan, args):
    gemini, agents = home(".gemini"), home(".agents")
    trim = short(add_skill(plan, agents))
    # Gemini CLI and Antigravity both read this file. Antigravity adds up every
    # global rules file, so the block must be in one of them only.
    others = [gemini / "AGENTS.md", gemini / "config" / "AGENTS.md", gemini / "config" / "GEMINI.md"]
    duplicate = next((path for path in others if plan.has_rules(path)), None)
    if duplicate:
        plan.note("skipped", f"{gemini / 'GEMINI.md'}: the rules are already in {duplicate}")
    else:
        plan.block(gemini / "GEMINI.md", trim)
    command = add_guard(plan, agents)
    plan.hook(gemini / "settings.json", "BeforeTool", "read_file|run_shell_command", command)
    plan.hook(gemini / "config" / "hooks.json", "PreToolUse", "run_command|read_file", command,
              group="token-economy")
    add_reader(plan, gemini / "agents" / "log-reader.md", "gemini-cli")
    add_reader(plan, gemini / "config" / "agents" / "log-reader.md", "antigravity")


def install_grok(plan, args):
    grok, agents, claude = config_dir("GROK_HOME", ".grok"), home(".agents"), home(".claude")
    trim = short(add_skill(plan, agents))
    # Grok Build reads ~/.claude unless that is turned off, so do not add a second copy.
    compat = "compat.claude" not in plan.text(grok / "config.toml")
    own_rules = grok / "rules" / "token-economy.md"
    if compat and plan.has_rules(claude / "CLAUDE.md"):
        plan.note("skipped", "Grok Build CLI rules: it reads them from ~/.claude/CLAUDE.md")
        if own_rules.exists():
            plan.note("do this", f"delete {own_rules}, or the rules load twice")
    else:
        plan.write(own_rules, rules(trim) + "\n")
    if compat and GUARD in plan.text(claude / "settings.json"):
        plan.note("skipped", "Grok Build CLI hook: it runs the one in ~/.claude/settings.json")
        add_guard(plan, claude)  # keep that copy current: older ones ignore Grok's input
    else:
        matcher = {"matcher": "Bash|Read", "hooks": [{"type": "command", "command": add_guard(plan, agents)}]}
        plan.write_json(grok / "hooks" / "token-economy.json", {"hooks": {"PreToolUse": [matcher]}})
    plan.write(PASTE, rules(trim) + "\n")
    plan.note("do this", f"Grok Build desktop (formerly Cursor): paste {PASTE} into Settings > Rules > "
                         "User Rules. Check the CLI with: grok inspect")


def install_muse(plan, args):
    muse = config_dir("XDG_CONFIG_HOME", ".config") / "muse"
    trim = short(add_skill(plan, home(".agents")))
    own_rules = muse / "AGENTS.md"
    # Without its own file Muse Code falls back to ~/.claude/CLAUDE.md; creating one would hide that.
    if not own_rules.is_file() and plan.has_rules(home(".claude", "CLAUDE.md")):
        plan.note("skipped", f"Muse Code rules: it falls back to ~/.claude/CLAUDE.md. "
                             f"If Muse does not show them, create {own_rules} and run again")
    else:
        plan.block(own_rules, trim)
    add_reader(plan, muse / "agents" / "log-reader.md", "muse")
    plan.note("skipped", "Muse Code hook: the format that blocks a call is not documented")


def skill_zip():
    """A reproducible archive with SKILL.md at its root, for upload in chat apps."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for file in skill_files():
            info = zipfile.ZipInfo(file.relative_to(SKILL).as_posix(), date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            archive.writestr(info, file.read_bytes())
    return buffer.getvalue()


def install_chat(plan, args):
    plan.files[ZIP] = skill_zip()
    plan.note("do this", f"paste {SHARED / 'chat-instructions.md'} into each chat app and, where it "
                         f"takes skills, upload {ZIP}. Steps: docs/platforms.md")


def install_project(plan, folder):
    """Rules and skill inside one repository: the only way to reach cloud agents."""
    if not folder.is_dir():
        raise OSError(f"{folder} is not a folder")
    add_skill(plan, folder / ".agents")
    plan.block(folder / "AGENTS.md", ".agents/skills/token-economy/scripts/trim_log.py")
    plan.note("do this", "commit these files. On a machine with the global setup the rules load twice")


# Claude Code goes first: later targets check what it put in ~/.claude.
INSTALLERS = {"claude": install_claude, "codex": install_codex, "gemini": install_gemini,
              "grok": install_grok, "muse": install_muse, "chat": install_chat}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--target", nargs="+", choices=(*INSTALLERS, "all"), metavar="NAME",
                        help=f"{', '.join(INSTALLERS)} or all (default: claude)")
    parser.add_argument("--project", type=Path, metavar="DIR",
                        help="add the rules and skill to one repository, for cloud agents and teammates")
    parser.add_argument("--dry-run", action="store_true", help="show what would change")
    parser.add_argument("--autocompact", default="400000", metavar="TOKENS",
                        help="Claude Code auto-compact window, set only if you have none (default 400000)")
    parser.add_argument("--no-autocompact", action="store_true")
    parser.add_argument("--subagent-model", metavar="MODEL",
                        help="Claude Code default model for subagents that name none, e.g. haiku")
    args = parser.parse_args()
    targets = args.target or ([] if args.project else ["claude"])
    plan = Plan()
    try:
        for name, install in INSTALLERS.items():
            if name in targets or "all" in targets:
                install(plan, args)
        if args.project:
            install_project(plan, args.project.expanduser().resolve())
    except (ValueError, TypeError, AttributeError, OSError) as error:
        sys.exit(f"Cannot continue: {error}. Nothing was changed.")
    plan.apply(args.dry_run)
    print("Dry run: nothing was written." if args.dry_run else "Done. Start a new session.")


if __name__ == "__main__":
    main()
