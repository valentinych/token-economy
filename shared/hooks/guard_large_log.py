#!/usr/bin/env python3
"""Pre-tool hook: stop an agent from loading a large log whole.

Denies a full file read, or a bare cat/less, of a log above the limit and says
what to do instead. A read with a small limit passes, as does any piped or
redirected command. If the hook itself fails, the call goes through.

One script for Claude Code, Codex, Gemini CLI, Antigravity and Grok Build: it
tells them apart by the shape of the input.
"""
import json
import os
import re
import shlex
import sys

MAX_LINES = int(os.environ.get("LOG_GUARD_MAX_LINES", "400"))
MAX_BYTES = int(os.environ.get("LOG_GUARD_MAX_BYTES", "60000"))
TRIM = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     "..", "skills", "token-economy", "scripts", "trim_log.py"))
SHELL_TOOLS = {"Bash", "run_shell_command", "run_command", "run_terminal_command"}
READ_TOOLS = {"Read", "read_file"}
PATH_KEYS = ("file_path", "absolute_path", "Path", "AbsolutePath", "path", "target_file")


def looks_like_log(path):
    name = os.path.basename(path).lower()
    extension = os.path.splitext(name)[1]
    if extension in (".log", ".out", ".trace") or ".log." in name:
        return True
    if extension not in (".txt", ""):
        return False  # never treat source files as logs
    return bool(re.search(r"(^|[_.\- ])logs?($|[_.\- \d])", name)) or "/logs/" in path.lower()


def too_big(path):
    if not os.path.isfile(path):
        return False
    if os.path.getsize(path) > MAX_BYTES:
        return True
    with open(path, "rb") as handle:
        return handle.read().count(b"\n") > MAX_LINES


def parse(event):
    """Return (tool, arguments, working directory, wants a plain decision)."""
    if "toolCall" in event:  # Antigravity
        call = event["toolCall"]
        roots = event.get("workspacePaths") or ["."]
        return call.get("name"), call.get("args") or {}, event.get("cwd") or roots[0], True
    if "toolName" in event:  # Grok Build
        return event["toolName"], event.get("toolInput") or {}, event.get("cwd") or ".", True
    gemini = event.get("hook_event_name") == "BeforeTool"
    return event.get("tool_name"), event.get("tool_input") or {}, event.get("cwd") or ".", gemini


def big_log(tool, args, cwd):
    """Return the path of the large log this call would load whole, or None."""
    if tool in READ_TOOLS:
        limit = args.get("limit")
        if args.get("EndLine"):
            limit = int(args["EndLine"]) - int(args.get("StartLine") or 1) + 1
        if limit and int(limit) <= MAX_LINES:
            return None
        paths = [args[key] for key in PATH_KEYS if args.get(key)][:1]
    elif tool in SHELL_TOOLS:
        command = args.get("command") or args.get("CommandLine") or ""
        if re.search(r"[|<>;&`$\n]", command):
            return None
        words = shlex.split(command)
        if words[:1] == ["rtk"]:
            words = words[1:]
        if words[:1] not in (["cat"], ["less"], ["more"], ["bat"], ["read"]):
            return None
        paths = [w for w in words[1:] if not w.startswith("-")]
    else:
        return None
    for path in paths:
        full = os.path.join(cwd, os.path.expanduser(path))
        if looks_like_log(full) and too_big(full):
            return full
    return None


def main():
    path, plain = None, False
    try:
        tool, args, cwd, plain = parse(json.load(sys.stdin))
        path = big_log(tool, args, cwd)
    except Exception:
        pass  # a broken guard must never block the agent
    if not path:
        if plain:
            print("{}")  # these tools expect JSON; no decision means allow
        return
    reason = (f"{os.path.basename(path)} is a large log; do not load it whole. "
              f"Run: python3 {shlex.quote(TRIM)} {shlex.quote(path)} . "
              f"For one section, read at most {MAX_LINES} lines from an offset. "
              "If that is not enough, give the path to a log-reader agent if you have one.")
    if plain:
        print(json.dumps({"decision": "deny", "reason": reason}))
    else:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                 "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}))


if __name__ == "__main__":
    main()
