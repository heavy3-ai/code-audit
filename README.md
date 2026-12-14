# Heavy3 Code Audit · `/h3`

**Turn a feature request into a plan your coding agents can follow. Then check their work against it.**

Run `/h3` in Claude Code or use the Python helper from your terminal. Claude, Codex and Gemini each propose a plan or review the same evidence independently. A fresh Claude session weighs all three answers and returns **one master plan or one review verdict**. Both tasks require the full council.

[Install on macOS or Linux](docs/INSTALL-MACOS-LINUX.md) · [Install on Windows](docs/INSTALL-WINDOWS.md) · [Configuration](docs/CONFIGURATION.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Heavy3](https://heavy3.ai/code-audit)

> [!IMPORTANT]
> **Run `/h3 doctor` first, especially after upgrading.** Your signed-in CLIs are the default. If `OPENROUTER_API_KEY` is already set, even in `skill/.env`, missing access can trigger **paid OpenRouter calls automatically**, without a separate confirmation. With all three accounts available, you need no API key.

## From a request to a reviewed change

| In Claude Code | What you get |
| --- | --- |
| `/h3 plan Recover offline drafts after reload. Keep each user's drafts private.` | A Markdown plan with ordered modules, dependencies, files to change, tests and a prompt you can copy for each task. |
| `/h3 review plan` | A separate review of the newest saved plan in this checkout. The council checks assumptions, dependencies and missing acceptance tests. |
| **Give the assignments to your coding agents.** | You choose who implements each module. `/h3` leaves implementation and commits to you. |
| `/h3 review --against plan` | A verdict on the tracked changes against the saved plan and original request, with locations, disagreements and next steps. |

For example, a storage assignment could ask an agent to save drafts by user and document ID. If the patch uses only the document ID, a review could flag that a second user on the same device might see the first user's draft and suggest an account-switch test.

## Accounts and limits

Each CLI uses its own account and allowance. `/h3` does not spend Heavy3.ai credits. A round starts with three independent calls in parallel, followed by a fourth call to Claude for synthesis.

| Sign in through | Account | Default model | Calls per round |
| --- | --- | --- | --- |
| `claude auth login` | Claude | Claude Fable 5.2 · xhigh | **2** including synthesis |
| `codex login` | ChatGPT | GPT 6.3 Astra · xhigh | **1** |
| `agy login` (Antigravity) | Google | Gemini 4 Neon High | **1** |

**When does OpenRouter take over?** A missing CLI, missing account login or explicit denial of the selected model by your plan switches only that member to its [configured OpenRouter model](skill/config.json). The others keep using their subscriptions. If just Gemini is missing, Claude and Codex still use their own accounts and only Gemini goes through OpenRouter. A configured key enables this automatically. OpenRouter bills your key based on model and token usage.

| Access missing at the start | Paid OpenRouter calls for one plan or review | Paid calls for `plan … --check` |
| --- | ---: | ---: |
| None | 0 | 0 |
| Only Codex or only Gemini | 1 | 2 |
| Only Claude | 2 | 4 |
| All three | 4 | 8 |

`--check` adds a second full round to review the saved plan. It reports corrections separately. Counts assume unchanged access and successful rounds. They exclude the host chat and any work your coding agents do.

- **Want subscriptions only?** Leave `OPENROUTER_API_KEY` unset in both the environment and `skill/.env`. If a required route is missing at preflight, the helper stops before sending any model prompts. For paid fallback, [configure a key](docs/CONFIGURATION.md#paid-fallback).
- **Out of quota?** Exhausted limits, timeouts, ambiguous errors and incomplete replies stop the round. They do not trigger paid retries or a smaller council. Calls already made can still count.
- **Check provider billing too.** [Claude Code](https://code.claude.com/docs/en/model-config) can use enabled extra usage without prompting. [Codex](https://help.openai.com/en/articles/12642688) can use purchased credits after included usage. The helper disables [Antigravity credit overages](https://antigravity.google/docs/settings/?tab=cli) for its session.

## Quick start

Use Git and Python 3.9+. On macOS or Linux, clone the repository and link the skill once. If `~/.claude/skills/h3` already exists, follow the [update instructions](docs/INSTALL-MACOS-LINUX.md#update). [Windows instructions](docs/INSTALL-WINDOWS.md) are available too.

```bash
git clone https://github.com/heavy3-ai/code-audit.git
cd code-audit
mkdir -p ~/.claude/skills
test -e ~/.claude/skills/h3 || ln -s "$PWD/skill" ~/.claude/skills/h3
```

Sign in through the CLIs above. Open Claude Code **in the project you want to work on** and run `/h3 doctor`. It checks logins, Gemini quota and any needed fallback routes without calling a council model. It cannot verify model eligibility, key validity or balances. Check the output before running the example.

**Prefer a terminal?** From your project, use the path to the clone. No skill link or Python packages are required for the default workflow, including automatic fallback.

```bash
python3 /path/to/code-audit/skill/scripts/h3.py doctor
python3 /path/to/code-audit/skill/scripts/h3.py plan "Recover offline drafts after reload. Keep each user's drafts private."
python3 /path/to/code-audit/skill/scripts/h3.py review plan
# After implementing the plan
python3 /path/to/code-audit/skill/scripts/h3.py review --against plan
```

## More ways to review

| In Claude Code | Target |
| --- | --- |
| `/h3` | Tracked changes first, then a relevant plan |
| `/h3 plan Add CSV export --check` | Create a plan, then have all three review it |
| `/h3 review docs/design.md` | An existing plan. `/h3 plan docs/design.md` also **reviews** that file. |
| `/h3 review` | Staged and unstaged changes relative to `HEAD`. Untracked files are excluded. |
| `/h3 review --staged` | Only staged changes |
| `/h3 review --commit` | The latest commit |
| `/h3 review HEAD~3..HEAD` | A Git revision range |
| `/h3 review --against docs/design.md` | Tracked changes against a specific plan |
| `/h3 pr 123` | A GitHub pull request. Claude Code gathers the PR with `gh`. |

**What gets shared?** Native planners can read the project. Fallback planners see only the supplied goal and context, so include relevant constraints and file details. Reviewers receive the selected evidence. Synthesis receives the original input and all three answers, including when Claude runs through OpenRouter. Check for private material before sending. Plans and original requests are saved locally [by checkout](docs/CONFIGURATION.md#plans-and-review-inputs).

## Upgrading from the original OpenRouter workflow

Both planning and review now use the full council by default. `--council` alone is redundant. For an explicit API review in Claude Code, use `/h3 --openrouter` (DeepSeek), `/h3 --openrouter --council` (GPT, Gemini and Grok), `/h3 --free` or `/h3 --model <name>`. These [legacy modes](docs/CONFIGURATION.md#legacy-openrouter-reviews) require `requests` and a key. Their cost confirmation applies only to those modes.

[How it works](docs/METHODOLOGY.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
