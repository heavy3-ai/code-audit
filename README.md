# Heavy3 Code Audit (`/h3`)

> **[View Landing Page](https://heavy3.ai/code-audit)** | **[heavy3.ai](https://heavy3.ai)**

Plan a change with Claude Code. Hand the resulting assignments to a coding agent, then
use Codex and Antigravity (`agy`) to check the plan or the actual implementation.
The skill is open source under the MIT license.

## Quick start

```bash
git clone https://github.com/heavy3-ai/code-audit.git
cd code-audit
mkdir -p ~/.claude/skills
ln -s "$PWD/skill" ~/.claude/skills/h3
```

Use Python 3.9+ and sign in through each native CLI you want to use. Run these commands
inside Claude Code from the project you want to work on.

```text
/h3 doctor
/h3 plan Add offline draft recovery without changing sign-in
/h3 review plan
/h3 review --against plan
```

`plan` reads the project and saves a Markdown plan with ordered modules, copyable
assignments and acceptance checks under `~/.local/state/h3/` (or `$XDG_STATE_HOME/h3/`),
grouped by checkout. It does not implement the plan. Add `--check` to have the draft
reviewed immediately. Use a specific Markdown path instead of `plan` to revisit an older draft.

```text
/h3 review                       # tracked changes relative to HEAD
/h3 review --by codex            # choose one reviewer to conserve quota
/h3 review --staged --by agy
/h3 review --commit --by claude
/h3 review HEAD~3..HEAD
/h3 review documents/design.md
/h3 pr 123                       # the host gathers evidence with gh
```

Bare `/h3` detects the target. The host summarizes findings. For direct terminal use,
run `python3 ~/.claude/skills/h3/scripts/h3.py` followed by `doctor`, `plan "goal"` or
`review` and the same options. Direct reviews print each independent answer.
The two reviewers receive the diff or plan, without unrelated files. Untracked files
are excluded. Check the scope for private material before sending it.

### Accounts and limits

- The default planner requests Claude Fable 5.2 at xhigh. Default reviewers use
  GPT 6.3 Astra via ChatGPT login and Gemini 4 Neon High via Google login. Adjust
  `subscriptions` in [skill/config.json](skill/config.json) for your own CLI access.
- The helper uses only Python's standard library. It does not read the skill's
  `.env`, forward provider keys or fall back to OpenRouter. A failed review is
  reported separately. Re-run just that reviewer with `--by`.
- Account sign-in does not guarantee zero extra cost. [Claude Code](https://code.claude.com/docs/en/model-config)
  can spend enabled usage credits without prompting in print mode. Disable paid overages
  for strict plan limits. [Codex](https://help.openai.com/en/articles/12642688) can
  use purchased credits after the included allowance. The helper turns off
  [agy credit overages](https://antigravity.google/docs/settings/?tab=cli) for its session.
  `doctor` checks login and quota signals, not model entitlement or remaining paid balances.

## Optional OpenRouter reviews

For API-backed reviews install `requests` and set `OPENROUTER_API_KEY` in the environment
or the skill's private `.env` file. Get a key at [OpenRouter](https://openrouter.ai/keys).
See [Windows setup](docs/INSTALL-WINDOWS.md).

| Mode | Typical API cost | Command |
|------|------|---------|
| Free | $0.00 | `/h3 --free` |
| Single | ~$0.003-0.008 | `/h3 --openrouter` |
| Council (3 models) | ~$0.11-0.18 | `/h3 --council` |

## Council Mode

3 specialized reviewers, run in parallel (web search optional, see [Configuration](docs/CONFIGURATION.md)):

| Role | Model | Focus |
|------|-------|-------|
| Correctness | GPT 6.2 Sol | Bugs, logic, edge cases |
| Performance | Gemini 4 Carbon | N+1, memory, scaling |
| Security | Grok 4.7 | Vulnerabilities, auth |

## Docs

- [Methodology](docs/METHODOLOGY.md) - How it works
- [Configuration](docs/CONFIGURATION.md) - Options
- [Troubleshooting](docs/TROUBLESHOOTING.md) - Common issues

## License

MIT License - see [LICENSE](LICENSE)
