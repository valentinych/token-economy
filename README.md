# token-economy

One set of rules that cuts token use, deployed to Claude Code, Codex, Gemini and Antigravity, Grok Build, Muse Code and the chat apps (ChatGPT, dots, Gemini, Perplexity).

## What is inside

| Path | What it is | When it costs tokens |
|---|---|---|
| `shared/rules.md` | Eight short rules for coding agents | Every session |
| `shared/chat-instructions.md` | Seven rules for chat apps, under 1,500 characters | Every chat |
| `shared/skill/` | Full rules, log filter, setup audit, how to measure | Description always; the rest on demand |
| `shared/log-reader.md` | Subagent that reads long logs on a cheaper model | When called |
| `shared/hooks/guard_large_log.py` | Refuses to load a large log whole | Only when it refuses |
| `install.py` | Puts each of these where the tool looks for it | — |

The layers back each other up: the rules are always there, the skill adds detail when needed, and the hook works even if the agent ignores both. Not every tool gets every layer: see [docs/platforms.md](docs/platforms.md).

## Install

Needs Python 3, on macOS or Linux. Preview first:

```bash
python3 install.py --dry-run --target all
```

```bash
python3 install.py --target all
```

| Option | Effect |
|---|---|
| `--target NAME …` | `claude` (default), `codex`, `gemini`, `grok`, `muse`, `chat` or `all` |
| `--project DIR` | Add the rules and skill to one repository, for cloud agents and teammates |
| `--autocompact 400000` | Claude Code auto-compact window; set only if you have none. `--no-autocompact` skips it |
| `--subagent-model haiku` | Claude Code default for subagents that name no model. Off by default: it also affects subagents that write code |

The installer copies files, adds a marked block to each tool's instruction file and adds one hook to its hook config. It keeps your other settings, backs up each file it changes as `<name>.bak-<time>` and changes nothing if a config file cannot be read. A hand-written "Token economy" section is left alone: delete it and run again to take this one.

Where two tools read the same file, it is written once. Grok Build and Muse Code also read `~/.claude`, so with Claude Code set up they get no second copy of the rules.

**Undo:** restore the backups, delete the `token-economy` skill folders, `guard_large_log.py` and the `log-reader` files, then remove the marked blocks and hook entries.

## What only you can do

| When | Do |
|---|---|
| Task or PR finished | `/clear` or a new session |
| Natural break in a long task | `/compact` (Gemini CLI `/compress`) |
| Session start feels heavy | Disable MCP servers this project does not use |
| Chat apps | Paste the instructions by hand: [docs/platforms.md](docs/platforms.md) |

To audit a project, ask the agent: "Audit this setup for token waste."

## Tests

```bash
python3 -m unittest discover -s tests
```
