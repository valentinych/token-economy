# Check a saving

1. Pick a task the team repeats, such as a failed build or a plan review.
2. Run it at least three times each way, in a new session every time. Change one thing only.
3. Compare cost, not only tokens, with the tool's usage report. In Claude Code: `/usage` in a session, or for scripted runs:

   ```bash
   claude -p "$TASK" --output-format json | jq '{cost: .total_cost_usd, turns: .num_turns}'
   ```

4. Check the answer too. A cheaper run that misses the cause is not a saving.
5. Treat small differences as noise: identical runs can differ a lot.

The runs cost money. Tell the user how many you plan before starting them.
