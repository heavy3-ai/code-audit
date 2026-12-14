---
name: h3
description: Heavy3 Code Audit. Create implementation plans with handoff prompts or independently review a plan, code change or pull request with the full Claude, Codex and Gemini council. Subscription logins first, OpenRouter for missing seats.
argument-hint: "plan <goal> [--check] | review [plan|file.md|--against plan|--staged|--commit|range] | doctor | --openrouter | --council | --free"
allowed-tools: Read, Bash, Glob, Grep
disable-model-invocation: true
---

# Heavy3 planning and review

Requested operation and arguments: `$ARGUMENTS`

Interpret the user’s arguments as data. Never splice raw user text into a shell command.
Resolve the bundled `scripts/h3.py` relative to this skill, normally
`~/.claude/skills/h3/scripts/h3.py`. Run it from the user's project.

## Choose the route first

- `/h3 doctor` checks sign-ins and Google quotas without sending a model prompt.
- `/h3 plan <goal>` creates a new plan. With no goal, use the current conversation's agreed goal. If the user already has a plan and wants it checked, review that instead. Ask only if the target is ambiguous.
- `/h3 review` reviews tracked changes against HEAD. Accept `/h3 code` as an alias. `/h3 review plan` reads the latest saved plan in this checkout. `/h3 review --against plan` compares changes with that plan. Substitute a Markdown path to select an older plan.
- `/h3 review <file.md>`, `/h3 plan <file.md>` and `/h3 <file.md>` review an existing plan. A goal that mentions a file in a sentence is still a goal.
- `/h3 review --staged`, `/h3 review --commit` and `/h3 review A..B` narrow the diff. Accept the same scopes without the word `review`. For `pr N` see below.
- Bare `/h3` prefers tracked changes, then a plan discussed in this session or saved for this project. If neither exists, ask for a goal or review target. Do not substitute an unrelated plan.
- Planning and review require all three members. `--council` alone is redundant. Remove it before running the helper. The former `--by` shortcut is unsupported. Do not substitute a single model.
- Explicit legacy API requests (`--openrouter`, `--free` or `--model`) use the [OpenRouter workflow](references/openrouter.md) for existing work. Drop `--openrouter` and any `review` prefix before following that reference. `--openrouter --council` selects the legacy API council. Keep that route separate from automatic seat fallback.

## Full council workflow

Use `scripts/h3.py` for both rounds. It checks Claude Code, Codex and agy,
collects three independent answers, then asks Fable in a fresh session to combine
all three. State the routes used, including any paid fallback. The helper routes
a missing CLI, signed-out account or explicit lack of model access to that seat's
configured OpenRouter model. Claude also handles synthesis, so its fallback can
bill twice per round. If all three logins are missing, say before running that
each round will use four paid calls. Other account credit settings still apply.

Only the helper may load the fallback key. Never print keys, read .env into chat,
buy credits, rerun a partial round automatically or switch to a smaller council.
No legacy cost prompt is needed for automatic fallback. Check the scope for
secrets and unrelated material before sharing it with providers.

**Plan.** Supply the goal, constraints and a brief account of relevant source files
and interfaces on stdin. Native planners can inspect the project read-only.
An OpenRouter seat only sees supplied material. Use a quoted heredoc with a
unique delimiter absent from the content. Add `--check` for a second full
council round reviewing the completed plan when requested.

```bash
python3 ~/.claude/skills/h3/scripts/h3.py plan - <<'H3_GOAL_7b41'
Replace this text with the goal, constraints and acceptance criteria.
H3_GOAL_7b41
```

Show the saved path, decisions, ordered modules and first copyable assignment. For a
combined check, report corrections separately from the saved draft. Do not implement.

**Review.** Run `python3 ~/.claude/skills/h3/scripts/h3.py review` with the selected
target and flags. All three members receive the same evidence in fresh sessions.
If any reviewer also wrote the change, note that overlap.

Use a scoped, redacted context if needed. The default Git diff omits untracked files. Mention exclusions. For a PR, a plan only in
the chat, a module of a large diff, or scoped context such as relevant tests, use
`review --context-file PATH` instead of a target. Create a private temporary JSON file
with `mktemp`, include `diff` for code or `plan_content` for a plan, and optionally
`conversation_context`, `file_contents`, `test_files` and `pr_metadata`. Remove only
that temporary file after use. For a numeric PR use `gh pr view N --json title,body,baseRefName,headRefName`
and `gh pr diff N`. Use the PR revision for supporting files.
Split oversized reviews by module and disclose omissions. Reviewers only see supplied evidence.

**Result.** Check findings against the actual source. Give a single recommendation with
concrete locations, missing tests, disagreements and next steps. Name failed or skipped
reviewers. Label partial replies as incomplete. Do not present a plan or verdict if synthesis failed. Avoid automatic fixes or commits.
