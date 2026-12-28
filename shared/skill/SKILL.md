---
name: token-economy
description: Cut token use and cost. Use before reading a long log or a build, test or CI output; before a broad code search, review or audit; when deciding whether to delegate reading to a subagent; for browser or UI checks; and when the user asks to spend fewer tokens or less money, to audit a setup for token waste, or to check whether a saving is real.
---

# Token economy

Cost comes from what enters the context and from the number of turns: every turn resends the conversation. Apply these quietly. A cheap answer that misses the cause is not a saving.

## Logs and noisy commands
1. Send output to a file: `npm test > "${TMPDIR:-/tmp}/run.log" 2>&1; echo "exit $?"`
2. Exit 0: report success. Do not read the log.
3. Failed: `python3 scripts/trim_log.py FILE`. The script is in this skill's folder; call it by its full path.
4. Cause not visible: search the original for the failing step, then read only those lines. Do not guess from a filtered log that shows no cause.
5. Still unclear: give the path to a `log-reader` agent, if you have one.

## Cap output before it enters the context
- Use quiet and summary forms first: `-q`, `git diff --stat`, `git log --oneline -n 20`, `--name-only`.
- Large JSON, API or MCP result: select fields (`jq`, query parameters, pagination).
- Search: matching files first, then matching lines, with a count limit. Skip dependencies, build output and lock files.

## Reading and editing
- Search for the symbol, then read that range.
- Do not re-read an unchanged file or rerun a command whose output you still have.
- Edit in place instead of rewriting a file.
- Batch independent tool calls in one turn.
- Stop exploring once you know enough to act.

## Delegation
Delegate only when the helper reads much, returns little and runs on a cheaper model than you.
- Set the helper's model explicitly. Without it, it may run on your model, which costs more than doing the work yourself. If you cannot choose its model, do not delegate.
- Never hand reading to a helper that copies your whole context (a fork).
- Brief it with what to find, where, what to return and a line limit.
- A known file or a few tool calls: do it yourself.

## Answers
- Reviews and analysis: findings only, worst first, at most 5 lines unless asked; say how many you left out.
- Give `path:line` instead of repeating code, diffs or plans.
- Do not spend effort shortening file edits.

## Browser checks
Search the page first. Take a full snapshot or screenshot only when the search misses.

## Long sessions
Suggest these in one line; the user runs them.
- Task or PR done: `/clear` or a new session.
- Natural break in a long task: compact, keeping decisions and open issues (`/compact`; Gemini CLI `/compress`; Cursor `/summarize`).
- Do not suggest changing the model or MCP servers mid-task: it breaks the prompt cache.

## Do not assume it saves
A token-saving tool or prompt trick can just as easily raise the cost. Measure it before adding it.

## Only when asked
- Reduce token use in a project or setup: follow [references/setup-audit.md](references/setup-audit.md).
- Check whether a change saves money: follow [references/measure.md](references/measure.md).
