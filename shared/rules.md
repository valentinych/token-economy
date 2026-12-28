<!-- token-economy:start -->
## Token economy

- Read less: search first, then read only the range you need. Do not re-read an unchanged file.
- Cap output at the source (quiet flags, `--stat`, `head`, `jq`) before it enters the context.
- Builds, tests, CI and other noisy commands: redirect to a file and check the exit code. On failure run `python3 {trim} FILE`. Never load a long log whole.
- Delegate only high-volume reading, and only to a cheaper model (set `model`). Never to a subagent on your own model.
- Make independent tool calls in one turn: every turn resends the conversation.
- Reviews and analysis: findings only, at most 5 lines unless asked; say how many you left out.
- Do not repeat files or diffs back; point to `path:line`.
- When a task is finished, suggest `/clear` in one line.
<!-- token-economy:end -->
