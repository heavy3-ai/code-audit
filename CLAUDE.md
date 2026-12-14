# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Heavy3 Code Audit (`/h3`) is a planning and review skill. The default path uses signed-in Claude Code, Codex and agy CLIs. See `skill/scripts/h3.py` for commands and `subscriptions.py` for native clients. Run `python3 skill/scripts/h3.py doctor` to check logins. Both planning and review require all three answers plus a Fable synthesis. Only missing seats use the OpenRouter fallback.

Explicit legacy OpenRouter reviews (separate from automatic fallback)
- **Single (--openrouter)**: DeepSeek V4 Pro, up to 200K tokens
- **Council (--openrouter --council)**: 3-model parallel review (GPT 6.2 Sol + Gemini 4 Carbon + Grok 4.7), up to 200K tokens
- **Free (--free)**: Rotating free models from OpenRouter

## Local Development Setup

See [setup and testing](CONTRIBUTING.md#development-setup). The default helper and automatic fallback use only the standard library. A key in the environment or `skill/.env` enables paid fallback without a confirmation. Missing access can trigger it, including twice for Claude. Quota exhaustion and ambiguous errors stop the round. Never print credentials.

## Architecture

The skill uses YAML frontmatter + markdown format in `SKILL.md` to define the skill manifest that Claude reads during `/h3` execution.

```
skill/
├── SKILL.md              # Skill manifest: YAML frontmatter + instructions for Claude
├── config.json           # User config (models, council_models, context budgets, web search)
├── TEST_PLAN.md          # Manual integration test plan
├── requirements-dev.txt  # pytest dependencies
└── scripts/
    ├── h3.py             # Plan storage, review inputs, and command routing
    ├── subscriptions.py  # Native account checks and CLI adapters
    ├── fallback.py       # Per-seat OpenRouter fallback
    ├── review.py         # Single + free modes: OpenRouter calls, prompts, pricing, cost estimate
    ├── council.py        # Council mode: 3 reviewers in parallel
    ├── list-free-models.py # OpenRouter free model discovery
    └── tests/            # pytest suite
```

**Explicit legacy OpenRouter data flow**
1. User invokes `/h3 --openrouter` in Claude Code
2. Claude reads SKILL.md, gathers context (git diff, files, docs)
3. Context compiled to JSON and passed to review script via `--context-file`
4. Script calls OpenRouter API, returns review
5. Claude synthesizes findings, proposes fixes for user approval

## Testing the Skill

### Automated Tests (pytest)

```bash
# Install test dependencies
cd skill && pip install -r requirements-dev.txt

# Run all tests
cd scripts && python -m pytest tests/ -v

# Run specific test file
python -m pytest tests/test_context.py -v
python -m pytest tests/test_review.py -v
python -m pytest tests/test_streaming.py -v
python -m pytest tests/test_council.py -v
```

### Manual Integration Tests

After symlinking, test in Claude Code:
- `/h3 review` - Review tracked changes
- `/h3 plan <goal>` - Create a plan
- `/h3 review plan` - Review the saved plan
- `/h3 pr <number>` - Review GitHub PR
- `/h3 --openrouter --council` - Legacy OpenRouter council review

### Testing Requirements

**Every new feature MUST have:**
1. **Unit tests** - Test individual functions/modules in isolation
2. **Integration tests** (for major features) - Test the full workflow end-to-end

**Before merging:**
- All existing tests must pass: `python -m pytest tests/ -v`
- New tests must be added for new functionality
- Test coverage should not decrease

## Legacy review details

- **Model shortcuts**: `--model gpt`, `--model deepseek`, `--model free` resolve to full OpenRouter model IDs
- **Context limits**: references/openrouter.md plans reviews around 200K tokens (~800K chars) and splits larger changes. Each reviewer is then cut at its own budget in `max_context_by_model`, which is in CHARACTERS, not tokens (~4 chars per token; e.g. GPT 6.2 Sol 650000 = ~160K tokens)
- **Large changes**: references/openrouter.md instructs Claude to detect >50 files or >10K lines and break into module-by-module reviews
- **PR review**: Uses `gh pr view` and `gh pr diff` for GitHub integration
- **Council synthesis**: Council mode outputs a comparison table across 3 reviewer perspectives (Correctness/Security/Performance)

## Updating Models

For the default council, align `subscriptions` with `subscriptions.openrouter` in `skill/config.json` and both example configs. Update README, configuration docs and tests together.

For legacy reviews, keep these files in sync.
- `skill/config.json`: model ids, the `_note`, and a `max_context_by_model` entry **in characters** that stays under the model's long-context price tier at ~2.5 chars per token
- `skill/scripts/review.py`: `MODEL_PRICING` (plus `SCHEDULED_PRICE_CHANGES` for an announced reprice), `MODEL_SHORTCUTS` and the `--model` help text; `skill/scripts/council.py`: `DEFAULT_COUNCIL_MODELS`
- `skill/references/openrouter.md` (pricing table, cost formula, examples), `README.md`, `docs/CONFIGURATION.md`, the legacy role tables in `docs/METHODOLOGY.md`, `examples/`, tests and `TEST_PLAN.md`
- On an announced reprice date, references/openrouter.md's cost section too: Claude quotes cost from it, not from `review.py`

Do NOT rename models inside research citations (the Sonar and Grok benchmark tables in `docs/METHODOLOGY.md`): they name the models that were measured.
