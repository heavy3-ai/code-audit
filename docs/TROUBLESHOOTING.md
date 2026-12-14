# Troubleshooting

Start with `/h3 doctor` in Claude Code or `python3 /path/to/code-audit/skill/scripts/h3.py doctor` in a terminal. On Windows, use `py -3` in place of `python3`. The helper checks accounts and routing without prompting council models. Never share credentials or a private diff when reporting a problem.

## An unexpected paid route appears

Stop before starting a plan or review. The helper checks the CLIs in the host's environment. A missing CLI, missing subscription login or explicit denial of model access can route that member to OpenRouter. Check each account in the same shell you use to launch Claude Code.

| Member | Check | Restore access |
| --- | --- | --- |
| Claude | `claude auth status` | `claude auth login` with a Claude subscription |
| Codex | `codex login status` | `codex login` with ChatGPT |
| Gemini | `agy usage` | `agy login` with Google |

The helper uses each CLI's own login. Check PATH if a binary is missing. Restart the host after changing settings. A successful login check cannot guarantee access to a particular model.

**To prevent paid fallback**, remove `OPENROUTER_API_KEY` from the host environment and from the installed skill's `.env`. An old key can enable charges automatically. Also review [provider overage settings](../README.md#accounts-and-limits).

## “Council unavailable. No prompts sent.”

All three members and Claude synthesis are required. Follow the reason for each blocked member.

- **Configure the fallback model and key** — Restore native access or opt into [paid fallback](CONFIGURATION.md#paid-fallback). Check the matching `subscriptions.openrouter` entry. The helper reads `.env` next to the installed `config.json`.
- **Quota or usage limit** — Wait for the provider's reset. Check `agy usage` for exhausted Gemini limits. Exhaustion does not authorize fallback.
- **Could not start, timed out or unexpected response** — Check the installed CLI version and login directly. A broken launcher or ambiguous response stops the run. Native account checks time out after 45 seconds each.
- **Check subscriptions in skill/config.json** — Merge the `subscriptions` section from [the current config](../skill/config.json) if you have an older customized file.

## Doctor passed but the round failed

- `doctor` checks for a key only if needed. It cannot verify API access, credit balances or model eligibility. Check the [OpenRouter model ID](https://openrouter.ai/models), [key](https://openrouter.ai/keys) and available credit if the API returns an error.
- Native generation has a 900-second timeout. The OpenRouter fallback connection uses a 600-second timeout. Check the cause before retrying. Some parallel calls may already have used quota or incurred charges.
- **Unsynthesized contributions** are partial results. A failed planning round leaves the last complete plan intact. If only the second round of `plan … --check` failed, run `/h3 review plan` to review the saved draft without paying for another planning round.

## The review is empty or checks the wrong plan

- Run `git status` and `git diff HEAD` in the intended project. The default review excludes untracked files. Stage only the files you intend to share for `/h3 review --staged`. Use `/h3 review --commit` for an already committed change.
- `plan` means the latest saved plan for this checkout across branches. Check the printed file path. Use `/h3 review path/to/plan.md` to review a particular plan or `/h3 review --against path/to/plan.md` to compare code to it.
- For oversized inputs or replies, [split by module](CONFIGURATION.md#plans-and-review-inputs). Each separate review consumes a full round.
- For `/h3 pr 123`, check `gh auth status` and access to the repository. The Claude Code skill gathers the PR. The Python helper accepts prepared evidence with `review --context-file PATH`.

## The skill or a dependency is missing

- Check that `~/.claude/skills/h3/SKILL.md` exists in the installed folder and restart Claude Code. See [macOS and Linux](INSTALL-MACOS-LINUX.md) or [Windows](INSTALL-WINDOWS.md).
- `requests` is required only for the [legacy API workflow](CONFIGURATION.md#legacy-openrouter-reviews). The default helper and its automatic fallback use the standard library.
- If `/h3 --free` stops working, check available models with `python3 ~/.claude/skills/h3/scripts/list-free-models.py` and update `free_model`. This setting never selects a free replacement for a missing subscription.
