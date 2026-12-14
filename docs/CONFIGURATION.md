# Configuration Reference

Edit `~/.claude/skills/h3/config.json` (or `%USERPROFILE%\.claude\skills\h3\config.json` on Windows):

```json
{
  "subscriptions": {
    "claude": "claude-fable-5-2",
    "effort": "xhigh",
    "codex": "gpt-6.3-astra",
    "agy": "gemini-4-neon-high",
    "openrouter": {
      "claude": "anthropic/claude-fable-5.2",
      "codex": "openai/gpt-6.3-astra",
      "agy": "google/gemini-4-neon"
    }
  },
  "model": "deepseek/deepseek-v4-pro",
  "free_model": "nvidia/nemotron-3-nano-30b-a3b:free",
  "council_models": {
    "correctness": "openai/gpt-6.2-sol",
    "performance": "google/gemini-4-carbon",
    "security": "x-ai/grok-4.7"
  },
  "reasoning": "high",
  "docs_folder": "documents",
  "max_context": 500000,
  "enable_web_search": false
}
```

## Signed-in CLIs

`subscriptions` uses native CLI model names. The effort applies to Claude and Codex.
For agy, pick a Gemini model and effort together from `agy models`. Run `/h3 doctor`
to check logins and fallback routes. Keep each `subscriptions.openrouter` entry
aligned with its native model. The helper uses the corresponding paid model for
a missing CLI, missing login or explicitly unavailable subscription model. See
[account and credit notes](../README.md#accounts-and-limits) before use.

Plans and reviews each require three independent contributions and one Claude
synthesis. The Claude route also applies to synthesis. Include relevant repo facts
with a direct terminal planning goal since API seats cannot inspect local files.
Review inputs over 300,000 characters need to be split into smaller modules.

## OpenRouter options

| Option | Description | Default |
|--------|-------------|---------|
| `model` | Model for single-model review | `deepseek/deepseek-v4-pro` |
| `free_model` | Model for `--free` flag | `nvidia/nemotron-3-nano-30b-a3b:free` |
| `council_models` | Models for council mode (see below) | GPT 6.2 Sol, Gemini 4 Carbon, Grok 4.7 |
| `reasoning` | Reasoning level (always `high` for code review) | `high` |
| `docs_folder` | Where your project documentation lives | `documents` |
| `max_context` | Character budget per reviewer (about 4 characters per token), used when a model has no entry in `max_context_by_model` | `500000` |
| `max_context_by_model` | Per-model character budgets (see Context Limits) | see `config.json` |
| `enable_web_search` | Enable web search for reviews | `false` |

---

## Web Search (Off by Default)

Web search is **off by default** since 2026-04-14: OpenRouter's `:online` + Exa plugin returned HTTP 500 for large review contexts (~180K+ tokens), and the fallback left answers cut off mid-stream.

To turn it on, set `"enable_web_search": true` in config.json. Single mode then adds the `:online` suffix with the Exa search plugin; council attaches OpenRouter's web plugin to each seat (the model's native search for Correctness, Exa for Performance and Security). Models can then reference up-to-date documentation, CVEs and best practices. It works best on small and medium reviews.

**Notes:**
- Exa search adds about $0.02 per reviewer per request (OpenRouter charges per result, 5 results by default); native search is priced by the model's provider
- Free models (`:free` suffix) do not support web search

---

## Council Models

Customize which models are used for each council role:

```json
{
  "council_models": {
    "correctness": "openai/gpt-6.2-sol",
    "performance": "google/gemini-4-carbon",
    "security": "x-ai/grok-4.7"
  }
}
```

| Role | Default Model | Focus Area |
|------|---------------|------------|
| `correctness` | `openai/gpt-6.2-sol` | Bugs, logic errors, edge cases, type safety |
| `performance` | `google/gemini-4-carbon` | N+1 queries, memory leaks, scaling issues |
| `security` | `x-ai/grok-4.7` | Vulnerabilities, auth, injection, data exposure |

**Notes:**
- You can override individual roles (unspecified roles use defaults)
- The same models are used for both code and plan reviews (with different prompts)
- With `enable_web_search: true`, each seat gets OpenRouter's web plugin (see Web Search above)

**Example: Use Claude for correctness:**
```json
{
  "council_models": {
    "correctness": "anthropic/claude-sonnet-5.5"
  }
}
```

---

## Context Limits

The skill plans reviews around **200K tokens (~800K characters)** and splits larger changes into modules. Each reviewer's input is then cut at its own character budget (`max_context_by_model`; about 4 characters per token):

| Model | Budget | Rationale |
|-------|--------|-----------|
| DeepSeek V4 Pro (single) | 1M chars (~250K tokens) | 1M-token window, low price |
| GPT 6.2 Sol (correctness) | 650K chars (~160K tokens) | Stays under GPT's 272K-token long-context price tier, even for dense content (down to ~2.4 chars per token) |
| Gemini 4 Carbon (performance) | 2M chars (~500K tokens) | 1M-token window |
| Grok 4.7 (security) | 480K chars (~120K tokens) | Stays under xAI's 200K-token price tier, even for dense content (down to ~2.4 chars per token) |

A model with no exact entry uses the first entry its id starts with (for example `openai/gpt-5` covers other GPT-5.x ids), otherwise `max_context` (500K chars). Dense content (JSON, lockfiles, minified code, Vietnamese or CJK docs) uses more tokens per character, so the token figures above are for typical code.

The context limit includes: diff + full file contents + documentation + test files. For very large PRs, the skill automatically breaks them into module-by-module reviews.

---

## Available Models (via OpenRouter)

| Mode | Model | Config Value | Price | Notes |
|------|-------|--------------|-------|-------|
| **Single** | DeepSeek V4 Pro | `deepseek/deepseek-v4-pro` | ~$0.435/$0.87 per 1M | **DEFAULT** - Strong reasoning at low cost |
| **Free** | Nemotron Nano | `nvidia/nemotron-3-nano-30b-a3b:free` | $0.00 | Rotating free model |
| **Council** | 3-Model Council | See `council_models` | ~$7.60/$34.80 per 1M | GPT 6.2 Sol + Gemini 4 Carbon + Grok 4.7 |

> The full `council.py` is in the public repo at `scripts/council.py`. You can read, audit, and modify it - it's MIT licensed. Council models are configurable via `council_models` in config.json.

---

## Free Models

Free tiers rotate on OpenRouter. Use the included utility to find current free models:

```bash
python ~/.claude/skills/h3/scripts/list-free-models.py

# Example output:
# FREE MODELS ON OPENROUTER (newest first)
# ------------------------------------------------------------
#  1. nvidia/nemotron-3-nano-30b-a3b:free                             2025-12-09
#  2. deepseek/deepseek-r1:free          [THINKING]            2025-01-20
#  3. google/gemini-2.0-flash:free       [THINKING]            2025-01-10
```

Or browse manually: [openrouter.ai/models](https://openrouter.ai/models?fmt=table&order=newest)

### Free Tier Limits (OpenRouter)

| Account Status | Daily Limit | Rate Limit |
|---------------|-------------|------------|
| New/Low-credit | 50 requests/day | 20 RPM |
| $10+ credits added | 1000 requests/day | 20 RPM |

**Notes:**
- Adding $10+ credits unlocks higher limits but keeps free model access
- Some free models may have stricter limits
- Heavy usage can trigger rate limiting

---

## Cost Comparison

For a typical small code review (~10K chars / ~2.5K tokens input):

| Mode | Estimated Cost | Quality |
|------|---------------|---------|
| **Single** (DeepSeek V4 Pro) | ~$0.003 | Excellent |
| **Free** | $0.00 | Very good |
| **Council** (3-Model) | ~$0.11 | Best (multi-perspective) |

For a larger review (~50K chars / ~12.5K tokens input): Single ~$0.008, Council ~$0.18

**The explicit `--openrouter` default is Single** (DeepSeek V4 Pro) for strong reasoning at very low cost. Use `--free` for zero cost, or `--openrouter --council` for the legacy council.
