# Configure planning and review

[Install on macOS or Linux](INSTALL-MACOS-LINUX.md) · [Install on Windows](INSTALL-WINDOWS.md) · [Command guide](../README.md#more-ways-to-review) · [Troubleshooting](TROUBLESHOOTING.md)

## Check your accounts

Run `/h3 doctor` in Claude Code, or `python3 /path/to/code-audit/skill/scripts/h3.py doctor` from a terminal. The helper checks the CLIs on your PATH, their login status and the Gemini quota reported by `agy`. It checks for a fallback key only when a member needs one. It sends no prompts to council models and cannot validate model access, the OpenRouter key or credit balances.

| Member | Sign in with | Check directly | Default CLI model | OpenRouter fallback |
| --- | --- | --- | --- | --- |
| Claude Code | `claude auth login` with a Claude subscription | `claude auth status` | `claude-fable-5-2` | `anthropic/claude-fable-5.2` |
| Codex | `codex login` with ChatGPT | `codex login status` | `gpt-6.3-astra` | `openai/gpt-6.3-astra` |
| Antigravity | `agy login` with Google | `agy usage` | `gemini-4-neon-high` | `google/gemini-4-neon` |

Each CLI manages its own credentials. API-key logins for Claude or Codex do not count as subscription logins. The helper excludes provider API keys from the environment it passes to native CLIs. Nothing draws on Heavy3.ai credits.

Review your account settings if you need a strict spending limit. [Claude Code](https://code.claude.com/docs/en/model-config) can spend enabled extra usage in print mode without asking. [Codex](https://help.openai.com/en/articles/12642688) can draw on purchased credits. The helper sets `useG1Credits` to `false` for its [Antigravity](https://antigravity.google/docs/settings/?tab=cli) session.

## Paid fallback

**Subscriptions only.** Leave `OPENROUTER_API_KEY` unset in both the environment and the installed skill's `.env` file. Check both locations if upgrading. Restart the host after changing its environment. This prevents OpenRouter charges through the helper. Each provider's own usage settings still apply.

**Allow automatic paid fallback.** Get an [OpenRouter key](https://openrouter.ai/keys) and check [current model pricing](https://openrouter.ai/models). Supply the key through the host environment or add one line in a private editor to `skill/.env` beside `config.json`. For a linked installation that is also `~/.claude/skills/h3/.env`. The line should read `OPENROUTER_API_KEY=your-key-here` with the placeholder replaced locally. The helper checks the environment first. Keep the file private and out of version control. Never paste the key into chat, a command example or an issue.

A key enables automatic spending **without a separate confirmation**. It does not force the whole council onto OpenRouter.

| Situation | What happens |
| --- | --- |
| Native account works | That member uses its own subscription. |
| CLI missing, signed out or no eligible account login | Preflight selects that member's paid fallback. If the key or model is missing, the round stops before sending any prompts. |
| Provider explicitly denies the model on this plan during a call | The helper tries that member's fallback. If unavailable, the round is incomplete. Other calls may already count. |
| Quota exhausted, rate limited, timed out, broken CLI or unclear error | The round stops without switching that member to paid API usage. |
| A reply or synthesis fails | Any returned contributions are incomplete. The helper does not issue a verdict or save a partial plan. |

**Count the calls.** One plan or review uses Claude, Codex and Gemini once each, then Claude once more to synthesize. Only missing Codex and Gemini? Expect two paid calls. Missing only Claude? Expect two as well, including the larger synthesis prompt. All three missing means four paid calls. `plan … --check` runs two full rounds, up to eight paid calls. A failed second round leaves the completed first plan saved. These counts exclude host chat and implementation work.

OpenRouter receives each affected prompt. A synthesis prompt contains the original material and all three independent answers. The helper prints the selected fallback model and reports cost when the API returns it. Check actual spending in [OpenRouter activity](https://openrouter.ai/activity).

## Model settings

Edit the `subscriptions` section of [skill/config.json](../skill/config.json) in your installed copy. Keep each CLI model aligned with its entry in `subscriptions.openrouter`. `subscriptions.effort` defaults to `xhigh` for Claude and Codex. The native Gemini model includes the effort in its name (see `agy models`). The Gemini fallback requests `high` effort.

The top-level `model`, `free_model`, `council_models` and `enable_web_search` settings affect only the explicit legacy reviews below. Choosing a free legacy model does **not** make automatic fallback free.

## Plans and review inputs

- The helper saves the original request and completed plan as Markdown under `$XDG_STATE_HOME/h3/<checkout-hash>/` or `~/.local/state/h3/<checkout-hash>/`. The hash uses the checkout's root path, so branches in one checkout share a plan history. Outside Git, the working directory determines the history. Use a specific Markdown path to select an older plan.
- Native planners can inspect the project read-only. OpenRouter planners see only the supplied material. Include constraints, interfaces and acceptance criteria in your goal. For a multiline goal, pipe it to `h3.py plan -`.
- Reviewers work from supplied evidence. The default diff covers tracked changes against `HEAD`. Check `git status` for untracked files and inspect `git diff HEAD` for private information. The Claude Code skill can gather a PR using `gh`.
- For a scoped or redacted review, use `h3.py review --context-file PATH` with a private JSON object containing a non-empty `diff` for code or `plan_content` for a plan. You can add `conversation_context`, `file_contents`, `test_files` and `pr_metadata`. Only include data safe to send. `--against plan` adds the saved plan to a code review.
- Split large work by module. The assembled prompt including instructions and JSON must fit **300,000 characters**. Synthesis including the replies must fit **450,000 characters**. Each module reviewed separately uses a new round.

## Legacy OpenRouter reviews

These Claude Code commands use the original API workflow for existing plans or code. Install `requests` in the Python environment used by the skill (`python3 -m pip install requests`, or `py -3 -m pip install requests` on Windows) and configure an OpenRouter key. The host estimates cost and asks for confirmation in this workflow. Automatic fallback uses the Python standard library and skips that prompt.

| Command | Setting | Default behavior |
| --- | --- | --- |
| `/h3 --openrouter` | `model` | Single DeepSeek V4 Pro review |
| `/h3 --openrouter --council` | `council_models` | GPT 6.2 Sol for correctness, Gemini 4 Carbon for performance, Grok 4.7 for security |
| `/h3 --free` | `free_model` | A rotating OpenRouter free model. Availability and limits vary. |
| `/h3 --model <name>` | Per-run override | An explicit model ID or supported shortcut |

See the [standard](../examples/config.standard.json) and [free](../examples/config.free.json) examples. Preserve your local settings when merging changes. Run `python3 ~/.claude/skills/h3/scripts/list-free-models.py` to check free model choices.

- `enable_web_search` defaults to `false`. Web search can increase charges and fail on large requests. Leave it off for free models.
- `max_context_by_model` sets character budgets per reviewer. An unmatched model falls back to `max_context` (500,000 characters). Large legacy inputs can be truncated. Keep the review focused.
- See the [legacy reference](../skill/references/openrouter.md) for context selection and cost estimation.
