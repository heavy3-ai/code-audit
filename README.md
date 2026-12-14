# Heavy3 Code Audit (`/h3`)

> **[View Landing Page](https://heavy3.ai/code-audit)** | **[heavy3.ai](https://heavy3.ai)**

Claude Code, Codex and Antigravity (`agy`) independently plan a change or review it.
Fable weighs all three answers against the original request, resolves disagreements
and produces one master plan or review verdict. Each round requires all three seats.
The skill is open source under the MIT license.

**Upgrading from the original OpenRouter skill?** Run `/h3 doctor` first.
The default now uses all three models. If all three native logins are missing
and a key is configured, a single round can incur four paid OpenRouter calls.
Use `/h3 --openrouter` for the previous single-model workflow.

## Quick start

```bash
git clone https://github.com/heavy3-ai/code-audit.git
cd code-audit
mkdir -p ~/.claude/skills
ln -s "$PWD/skill" ~/.claude/skills/h3
```

Use Python 3.9+ and sign in through the native CLIs you have. Run these commands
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
/h3 review --staged
/h3 review --commit
/h3 review HEAD~3..HEAD
/h3 review documents/design.md
/h3 pr 123                       # the host gathers evidence with gh
```

Bare `/h3` detects the target. For direct terminal use, run
`python3 ~/.claude/skills/h3/scripts/h3.py` followed by `doctor`, `plan "goal"` or
`review` and the same options. The review uses supplied evidence only. Untracked
files are excluded. Check the scope for private material before sending it.

### Accounts and limits

- Each planning or review round uses Claude Fable 5.2 xhigh, GPT 6.3 Astra xhigh and
  Gemini 4 Neon High in parallel. A fourth invocation asks Fable to synthesize.
  `plan --check` runs both rounds. The former single-reviewer flag has been removed.
- Each seat prefers its native login. If the CLI or account login is missing,
  or the account explicitly lacks model access, that seat automatically uses
  the matching **paid OpenRouter model** in [skill/config.json](skill/config.json).
  Set `OPENROUTER_API_KEY` in the environment or the skill's private `.env` for
  fallback. Only the helper reads the key. It is never passed to model CLIs.
  OpenRouter receives the affected prompt and can receive the council answers
  when Claude needs fallback for synthesis. That can mean two paid calls per round.
- An exhausted quota, timeout, ambiguous error or incomplete response stops the
  round. No partial plan replaces the last complete plan. Run `/h3 doctor` to
  inspect login and fallback routes without model calls. It checks local key
  presence if needed. It cannot validate the key, models or balances.
- Account sign-in does not guarantee zero extra cost. [Claude Code](https://code.claude.com/docs/en/model-config)
  can spend enabled usage credits without prompting in print mode. Disable paid overages
  for strict plan limits. [Codex](https://help.openai.com/en/articles/12642688) can
  use purchased credits after the included allowance. The helper turns off
  [agy credit overages](https://antigravity.google/docs/settings/?tab=cli) for its session.

## Explicit legacy OpenRouter reviews

For the legacy review scripts install `requests` and set `OPENROUTER_API_KEY` in the environment
or the skill's private `.env` file. Get a key at [OpenRouter](https://openrouter.ai/keys).
See [Windows setup](docs/INSTALL-WINDOWS.md).

| Mode | Typical API cost | Command |
|------|------|---------|
| Free | $0.00 | `/h3 --free` |
| Single | ~$0.003-0.008 | `/h3 --openrouter` |
| Council (3 models) | ~$0.11-0.18 | `/h3 --openrouter --council` |

## Legacy OpenRouter council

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
