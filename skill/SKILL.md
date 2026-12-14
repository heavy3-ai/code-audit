---
name: h3
description: Heavy3 Code Audit. Create implementation plans with handoff prompts or independently review a plan, code change or pull request using signed-in coding CLIs. Optional OpenRouter reviews.
argument-hint: "plan <goal> [--check] | review [plan|file.md|--against plan|--staged|--commit|range] [--by codex|agy|claude] | doctor | --openrouter | --council | --free"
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
- Only explicit `--openrouter`, `--free`, `--model` or `--council` selects the [OpenRouter workflow](references/openrouter.md). Read it then, dropping `--openrouter` and the optional `review` prefix. These modes review existing work only. Resolve incompatible requests before sending anything.

## Signed-in CLI workflow

The new commands use native account logins and no OpenRouter key. Never inspect secrets,
read the skill's .env, switch billing routes, buy credits, or retry on another provider.
State which services receive the material. Provider overage settings still apply.
Skip OpenRouter's cost estimate and confirmation for these commands. Avoid sending secrets,
unrelated conversation history and private data outside the requested scope.

**Plan.** Supply the goal and relevant user constraints on stdin. Use a quoted heredoc with
a unique delimiter absent from the content. Claude Code can read the project. The default
planner is Fable 5.2 at xhigh. Append `--check` only when the user requests a review
as well. Append `--by codex` or `--by agy` to that check for a single reviewer.

```bash
python3 ~/.claude/skills/h3/scripts/h3.py plan - <<'H3_GOAL_7b41'
Replace this text with the goal, constraints and acceptance criteria.
H3_GOAL_7b41
```

Show the saved path, decisions, ordered modules and first copyable assignment. For a
combined check, report corrections separately from the saved draft. Do not implement.

**Review.** Run `python3 ~/.claude/skills/h3/scripts/h3.py review` with the selected
target and flags. Codex and Gemini via agy receive the same evidence independently.
`--by codex`, `--by agy` or `--by claude` selects one reviewer. If the author is
known, avoid using it as the sole judge. Identify any same-model review.

Check the selected scope for sensitive changes before sending it. Use a scoped,
redacted context if needed. The default Git diff omits untracked files. Mention exclusions. For a PR, a plan only in
the chat, a module of a large diff, or scoped context such as relevant tests, use
`review --context-file PATH` instead of a target. Create a private temporary JSON file
with `mktemp`, include `diff` for code or `plan_content` for a plan, and optionally
`conversation_context`, `file_contents`, `test_files` and `pr_metadata`. Remove only
that temporary file after use. For a numeric PR use `gh pr view N --json title,body,baseRefName,headRefName`
and `gh pr diff N`. Use the PR revision for supporting files.
Split oversized reviews by module and disclose omissions. Reviewers only see supplied evidence.

**Result.** Check findings against the actual source. Give a single recommendation with
concrete locations, missing tests, disagreements and next steps. Name failed or skipped
reviewers. Partial results never count as consensus. Avoid automatic fixes or commits.
