# Where it goes

Checked on 28 December 2026. These tools change quickly: preview with `--dry-run`, then confirm in the tool.

## Coding agents: `install.py --target …`

| Tool (target) | Rules | Skill | Log guard | Log reader |
|---|---|---|---|---|
| Claude Code (`claude`) | `~/.claude/CLAUDE.md` | `~/.claude/skills` | `~/.claude/settings.json` | `~/.claude/agents`, Haiku |
| Codex CLI, IDE, desktop (`codex`) | `~/.codex/AGENTS.md`, and `AGENTS.override.md` if present | `~/.agents/skills` | `~/.codex/hooks.json` | `~/.codex/agents`, gpt-6-luna |
| Antigravity (`gemini`) | `~/.gemini/GEMINI.md` | `~/.agents/skills` | `~/.gemini/config/hooks.json` | `~/.gemini/config/agents`, flash |
| Gemini CLI (`gemini`) | `~/.gemini/GEMINI.md` | `~/.agents/skills` | `~/.gemini/settings.json` | `~/.gemini/agents`, 3.5 Flash-Lite |
| Grok Build CLI (`grok`) | from `~/.claude` if set up there, else `~/.grok/rules` | `~/.agents/skills` | Claude's hook if present, else `~/.grok/hooks` | none |
| Grok Build desktop, formerly Cursor (`grok`) | paste `dist/grok-build-desktop-rules.md` into Settings > Rules | `~/.agents/skills` | none | none |
| Muse Code (`muse`) | from `~/.claude/CLAUDE.md` if set up there, else `~/.config/muse/AGENTS.md` | `~/.agents/skills` | none: the blocking format is not documented | `~/.config/muse/agents`, Muse Ember |

Gemini CLI now serves paid API keys and enterprise accounts; other accounts moved to Antigravity.

After installing:

- **Codex:** run `/hooks` and trust the guard. Codex skips it until you do.
- **Grok Build CLI:** `grok inspect` lists what it loaded.
- **Other tools:** start a session and ask which instructions and skills it has.

## Chat apps: by hand

`python3 install.py --target chat` builds `dist/token-economy-skill.zip`. Add [chat-instructions.md](../shared/chat-instructions.md) to the instructions you already have; do not replace them.

| App | Where to paste | Where to upload the zip |
|---|---|---|
| ChatGPT | Settings > Personalization > Custom instructions (1,500 characters on Free and Go, 5,000 on paid plans) | Business, Enterprise, Healthcare, Edu: Skills > Add > Upload from your computer |
| ChatGPT dots | Tell the dot to save them, or Customize > Behavior on mobile. Separate from ChatGPT's instructions | Not needed: a dot connected to your computer can use local skills and start Codex tasks |
| Gemini app | Personal context > Your instructions for Gemini > Add | Customize > Skills (web and Mac) |
| Perplexity | Settings > Personalization, or a project's instructions (up to 8,000 characters) | Computer: Plugins > Add custom > Upload plugin or skill |
| Meta AI app | No custom instructions setting found | — |

## Cloud agents

An agent running in a vendor's cloud sees the repository, not your home folder:

```bash
python3 install.py --project /path/to/repo
```

This adds the skill under `.agents/skills` and the rules to `AGENTS.md`. Commit both. On a machine that also has the global setup, the rules load twice.

## How sure this is

| What | Basis |
|---|---|
| Claude Code | Skill seen loading on a real install |
| Codex rules, skill and `log-reader` role | Checked with Codex 0.180.0-alpha in a temporary home |
| Codex hook | Vendor docs; not run |
| Grok Build desktop reads `~/.agents/skills` | Seen on an installed copy |
| Antigravity, Gemini CLI, Grok Build CLI | Vendor docs; not installed on the test machine |
| Muse Code user rules file and `CLAUDE.md` fallback | Third-party sources only. They also say it may load Codex's global rules, which would load them twice |
| Chat app menus and limits | Vendor help pages; the zip layout ChatGPT accepts is not documented |

## Sources

- Codex: [AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md), [skills](https://learn.chatgpt.com/docs/build-skills), [hooks](https://learn.chatgpt.com/docs/hooks), [subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)
- ChatGPT: [custom instructions](https://help.openai.com/en/articles/8096356-custom-instructions-in-chatgpt), [skills](https://help.openai.com/en/articles/20001066-skills-in-chatgpt), [dots](https://help.openai.com/en/articles/20001530-getting-started-with-your-dot)
- Antigravity: [rules](https://antigravity.google/docs/rules/), [skills](https://antigravity.google/docs/skills/), [hooks](https://antigravity.google/docs/hooks/), [subagents](https://antigravity.google/docs/subagents/)
- Gemini CLI: [GEMINI.md](https://geminicli.com/docs/cli/gemini-md/), [hooks](https://geminicli.com/docs/hooks/reference/), [subagents](https://geminicli.com/docs/core/subagents/)
- Gemini app: [instructions](https://support.google.com/gemini/answer/16598625)
- Grok Build: [user guide](https://github.com/xai-org/grok-build/tree/main/crates/codegen/xai-grok-pager/docs/user-guide), [rename of Cursor](https://getunblocked.com/blog/cursor-is-now-grok-build-rules-and-context/) (third party)
- Perplexity: [skills](https://www.perplexity.ai/help-center/en/articles/13914413-how-to-use-computer-skills), [projects](https://www.perplexity.ai/help-center/en/articles/10352961-what-are-projects)
- Muse Code: [configuration](https://dev.meta.ai/docs/muse-code/configuration), [subagents](https://dev.meta.ai/docs/muse-code/agents)
