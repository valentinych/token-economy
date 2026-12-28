# Setup audit

Report each finding as: what you saw, the change, the expected effect. Change configuration only after the user agrees.

1. **Always-loaded instructions** (CLAUDE.md, AGENTS.md, imported files). Keep what every session needs. Move rules for occasional work (PRs, branching, releases, migrations) into skills whose descriptions name the situations. Delete rules that repeat the code or config, or that the current model no longer needs.
2. **MCP servers.** Ask the user to check what the tool has loaded (Claude Code: `/context` and `/mcp`) and disable servers this project does not use. An unused server with all tools loaded costs tokens on every request. Where tool definitions load on demand, the saving is smaller.
3. **Custom subagents.** Every one that mostly reads names a cheaper model. Claude Code only: `env.CLAUDE_CODE_SUBAGENT_MODEL` sets the default for those that name none, including ones that write code, so say so before proposing it. Before Claude Code 2.1.251 it overrode every model. Built-in Explore and Plan follow it only with `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` (2.1.257+), which also overrides every `model:`.
4. **Context size.** For long sessions, compact at about 400K tokens (Claude Code: `/autocompact 400k`). A much lower limit can lose details.
5. **Noisy commands the project runs often.** Add a quiet flag or a wrapper that filters output. Check the filter on a real failure: if it drops the real error, the next agent explains the wrong one.
6. **Browser tests.** Keep Playwright MCP up to date, and add to the project instructions: "Search the page with the find tool first. Take a full snapshot only if the search does not return what you need."
7. **Token-saving add-ons.** For each installed one, propose measuring it or removing it. Do not assume they help.
8. **Models.** A stronger model for multi-step work, a cheaper one for small well-defined tasks, switched between tasks and not during one. After moving to a new model, reread its prompting guide and prune old rules.
