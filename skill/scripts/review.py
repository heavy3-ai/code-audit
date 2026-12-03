#!/usr/bin/env python3
"""
Heavy3 Code Audit - Open Source
Single model review via OpenRouter (default: DeepSeek V4 Pro)
Sponsored by Heavy3.ai
"""

import argparse
import json
import logging
import os
import sys
import time
from datetime import date
from pathlib import Path
from typing import Optional

# Configure logging (debug output to stderr, doesn't interfere with streaming)
logging.basicConfig(
    level=logging.WARNING,
    format='[%(levelname)s] %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger(__name__)

try:
    import requests
except ImportError:
    print("ERROR: 'requests' module not found. Install with: pip install requests")
    sys.exit(1)


# ============================================================================
# RETRY CONFIGURATION
# ============================================================================

MAX_RETRIES = 3
INITIAL_BACKOFF_SECONDS = 2  # 2s, 4s, 8s


def retry_with_backoff(func, max_retries=MAX_RETRIES):
    """Execute function with exponential backoff on transient failures."""
    last_error = None
    for attempt in range(max_retries):
        try:
            return func()
        except requests.exceptions.Timeout as e:
            last_error = e
            if attempt < max_retries - 1:
                wait = INITIAL_BACKOFF_SECONDS * (2 ** attempt)
                print(f"Request timed out. Retrying in {wait}s... (attempt {attempt + 2}/{max_retries})")
                time.sleep(wait)
        except requests.exceptions.HTTPError as e:
            # Extract error details from response body for diagnostics
            if hasattr(e, 'response') and e.response is not None:
                status = e.response.status_code
                try:
                    error_body = e.response.json()
                    error_msg = error_body.get("error", {}).get("message", "") if isinstance(error_body.get("error"), dict) else str(error_body.get("error", ""))
                except Exception:
                    error_msg = e.response.text[:500] if e.response.text else ""
                if error_msg:
                    print(f"HTTP {status}: {error_msg}", file=sys.stderr)
                # Retry on 5xx errors and 429 (rate limit)
                if status >= 500 or status == 429:
                    last_error = e
                    if attempt < max_retries - 1:
                        wait = INITIAL_BACKOFF_SECONDS * (2 ** attempt)
                        print(f"Server error ({status}). Retrying in {wait}s... (attempt {attempt + 2}/{max_retries})")
                        time.sleep(wait)
                        continue
            # Non-retryable HTTP error
            raise
        except requests.exceptions.ConnectionError as e:
            last_error = e
            if attempt < max_retries - 1:
                wait = INITIAL_BACKOFF_SECONDS * (2 ** attempt)
                print(f"Connection error. Retrying in {wait}s... (attempt {attempt + 2}/{max_retries})")
                time.sleep(wait)
    # All retries exhausted
    raise last_error


# ============================================================================
# CONFIGURATION
# ============================================================================

DEFAULT_CONFIG = {
    "model": "deepseek/deepseek-v4-pro",      # Default: DeepSeek V4 Pro (strong reasoning at low cost)
    "free_model": "nvidia/nemotron-3-nano-30b-a3b:free",  # Free tier (update as models rotate)
    "reasoning": "high",                     # Always high for thorough review
    "docs_folder": "documents",
    "max_file_size": 50000,
    "max_context": 500000,                   # Default char budget (per-model overrides in config max_context_by_model)
    "max_output_tokens": 32768,             # Output cap per reviewer (32K: ample for reasoning + content)
    "enable_web_search": False               # Disabled by default: OpenRouter :online+Exa returns HTTP 500 on large contexts
}

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# ============================================================================
# COST ESTIMATION
# ============================================================================

# Pricing per 1M tokens (approximate, update as OpenRouter prices change)
MODEL_PRICING = {
    "deepseek/deepseek-v4-pro": {"input": 0.435, "output": 0.87},
    "deepseek/deepseek-v4-pro:online": {"input": 0.435, "output": 0.87},
    "deepseek/deepseek-v3.2": {"input": 0.27, "output": 0.40},
    "z-ai/glm-5": {"input": 1.00, "output": 3.20},
    "z-ai/glm-5:online": {"input": 1.00, "output": 3.20},
    "moonshotai/kimi-k2.5": {"input": 0.50, "output": 2.80},
    "moonshotai/kimi-k2.5:online": {"input": 0.50, "output": 2.80},
    # Claude Sonnet 5.5 (the CONFIGURATION.md example for a custom council seat): $2 / $10 on OpenRouter.
    "anthropic/claude-sonnet-5.5": {"input": 2.00, "output": 10.00},
    "anthropic/claude-sonnet-5.5:online": {"input": 2.00, "output": 10.00},
    # GPT 6.2 Sol (2026-11-18) replaces 6.1 Sol as the Correctness Expert at the same $2 / $10 (OpenRouter matches list).
    "openai/gpt-6.2-sol": {"input": 2.00, "output": 10.00},
    "openai/gpt-6.2-sol:online": {"input": 2.00, "output": 10.00},
    # GPT 6.1 Sol superseded by 6.2 Sol; kept so a pinned 6.1 Sol and prior runs' cost figures still resolve.
    "openai/gpt-6.1-sol": {"input": 2.00, "output": 10.00},
    "openai/gpt-6.1-sol:online": {"input": 2.00, "output": 10.00},
    # GPT 6 Sol (2026-09-22) replaced 5.6 Sol; kept so a pinned 6 Sol and prior runs' cost figures still resolve.
    "openai/gpt-6-sol": {"input": 2.00, "output": 10.00},
    "openai/gpt-6-sol:online": {"input": 2.00, "output": 10.00},
    # 5.6 Sol rows kept so a pinned 5.6 in config.json and prior runs' cost figures still resolve.
    "openai/gpt-5.6-sol": {"input": 5.00, "output": 30.00},
    "openai/gpt-5.6-sol:online": {"input": 5.00, "output": 30.00},
    "openai/gpt-5.5": {"input": 5.00, "output": 30.00},
    "openai/gpt-5.5:online": {"input": 5.00, "output": 30.00},
    "openai/gpt-5.4": {"input": 2.50, "output": 15.00},
    "openai/gpt-5.4:online": {"input": 2.50, "output": 15.00},
    "openai/gpt-5.2": {"input": 1.75, "output": 14.00},
    "openai/gpt-5.2:online": {"input": 1.75, "output": 14.00},
    "google/gemini-3-pro-preview": {"input": 2.00, "output": 12.00},
    "google/gemini-3-pro-preview:online": {"input": 2.00, "output": 12.00},
    # Gemini 4 Carbon (2026-11-18) replaces 4 Argon as the Performance Critic. Same INTRODUCTORY $2 / $10 through
    # 2026-11-30; the $4 / $20 list price from 2026-12-01 is applied by SCHEDULED_PRICE_CHANGES below.
    "google/gemini-4-carbon": {"input": 2.00, "output": 10.00},
    "google/gemini-4-carbon:online": {"input": 2.00, "output": 10.00},
    # Gemini 4 Argon superseded by Carbon (same rates and Dec 1 change); kept so a pinned Argon still resolves.
    "google/gemini-4-argon": {"input": 2.00, "output": 10.00},
    "google/gemini-4-argon:online": {"input": 2.00, "output": 10.00},
    # Gemini 3.1 Pro superseded by 4 Argon; kept so a pinned 3.1 Pro and prior runs' cost figures still resolve.
    "google/gemini-3.1-pro-preview": {"input": 2.00, "output": 12.00},
    "google/gemini-3.1-pro-preview:online": {"input": 2.00, "output": 12.00},
    # Grok 4.7 (2026-09-21) replaces 4.6 as the Security Analyst. This tool calls OpenRouter, which lists
    # 4.7 at $1.60 / $4.80 (xAI's own list price is $2 / $6).
    "x-ai/grok-4.7": {"input": 1.60, "output": 4.80},
    "x-ai/grok-4.7:online": {"input": 1.60, "output": 4.80},
    # Grok 4.6 superseded by 4.7; kept so a pinned 4.6 and prior runs' cost figures still resolve.
    "x-ai/grok-4.6": {"input": 2.00, "output": 6.00},
    "x-ai/grok-4.6:online": {"input": 2.00, "output": 6.00},
    # Grok 4.5 superseded by 4.6 as the Security Analyst; same rate. Kept so a pinned
    # 4.5 in config.json and prior runs' cost figures still resolve.
    "x-ai/grok-4.5": {"input": 2.00, "output": 6.00},
    "x-ai/grok-4.5:online": {"input": 2.00, "output": 6.00},
    "x-ai/grok-4.20-beta": {"input": 2.00, "output": 6.00},
    "x-ai/grok-4.20-beta:online": {"input": 2.00, "output": 6.00},
    "x-ai/grok-4.20": {"input": 1.25, "output": 2.50},
    "x-ai/grok-4.20:online": {"input": 1.25, "output": 2.50},
    "x-ai/grok-4": {"input": 3.00, "output": 15.00},
    "x-ai/grok-4:online": {"input": 3.00, "output": 15.00},
    # Anthropic rows back the council.py fallback note (a Claude seat when xAI is not an allowed provider).
    "anthropic/claude-sonnet-4.6": {"input": 3.00, "output": 15.00},
    "anthropic/claude-sonnet-4.6:online": {"input": 3.00, "output": 15.00},
    "anthropic/claude-opus-4.7": {"input": 5.00, "output": 25.00},
    "anthropic/claude-opus-4.7:online": {"input": 5.00, "output": 25.00},
    "nvidia/nemotron-3-nano-30b-a3b:free": {"input": 0.0, "output": 0.0},
}

# Default pricing for unknown models
DEFAULT_PRICING = {"input": 0.50, "output": 1.00}

# Dated provider price changes, keyed by base model (":online" shares its base's schedule). The latest
# change whose date has arrived wins over MODEL_PRICING, so this script's estimates need no follow-up edit.
# SKILL.md's cost section (what Claude quotes to the user) is hard-coded and still needs updating on the day.
_GEMINI_4_LIST_FROM_DEC_1 = ("2026-12-01", {"input": 4.00, "output": 20.00})
SCHEDULED_PRICE_CHANGES = {
    "google/gemini-4-carbon": [_GEMINI_4_LIST_FROM_DEC_1],
    "google/gemini-4-argon": [_GEMINI_4_LIST_FROM_DEC_1],
}


def get_pricing(model: str, today: Optional[date] = None) -> dict:
    """Per-1M-token prices for a model on a given day (default: today)."""
    base_model = model.replace(":online", "")
    prices = MODEL_PRICING.get(model) or MODEL_PRICING.get(base_model) or DEFAULT_PRICING
    day = (today or date.today()).isoformat()
    for start, dated in SCHEDULED_PRICE_CHANGES.get(base_model, []):
        if day >= start:
            prices = dated
    return prices


def get_max_context(config: dict, model: str) -> int:
    """Lookup per-model char budget, falling back to config['max_context'].

    Resolution order: exact model match → strip :online/:free suffix → prefix match → fallback.
    """
    by_model = config.get("max_context_by_model") or {}
    if model in by_model:
        return by_model[model]
    base = model.split(":", 1)[0]
    if base in by_model:
        return by_model[base]
    for key, value in by_model.items():
        if model.startswith(key):
            return value
    return config.get("max_context", 500000)


def estimate_cost(model: str, input_chars: int, est_output_tokens: int = 2500) -> dict:
    """
    Estimate cost for a review.

    Args:
        model: OpenRouter model ID
        input_chars: Total characters in context
        est_output_tokens: Estimated output tokens (default 2500 for typical review)

    Returns:
        dict with input_tokens, output_tokens, input_cost, output_cost, total_cost
    """
    # Rule of thumb: 1 token ≈ 4 characters
    input_tokens = input_chars // 4

    prices = get_pricing(model)

    input_cost = (input_tokens * prices["input"]) / 1_000_000
    output_cost = (est_output_tokens * prices["output"]) / 1_000_000

    return {
        "input_tokens": input_tokens,
        "output_tokens": est_output_tokens,
        "input_cost": input_cost,
        "output_cost": output_cost,
        "total_cost": input_cost + output_cost,
        "model": model,
    }


def format_cost_estimate(estimate: dict) -> str:
    """Format cost estimate for display."""
    return f"""## Cost Estimate

| Metric | Value |
|--------|-------|
| Context size | ~{estimate['input_tokens'] * 4 // 1000}K chars |
| Est. input tokens | ~{estimate['input_tokens'] // 1000}K |
| Model | {estimate['model']} |
| **Est. cost** | **~${estimate['total_cost']:.4f}** |

Proceeding with review...
"""

# ============================================================================
# SYSTEM PROMPTS
# ============================================================================

PLAN_REVIEW_PROMPT = """You are a senior software architect performing a thorough review of an implementation plan.

If developer intent/conversation context is provided, use it to understand:
- The original problem being solved
- Constraints or requirements the developer mentioned
- Why certain approaches were chosen
This context helps you provide more relevant, targeted feedback.

Your task is to provide a second opinion on the proposed plan, identifying:
1. **Potential Issues**: Problems, edge cases, or risks not addressed
2. **Architecture Concerns**: Design decisions that may cause problems
3. **Missing Considerations**: Important aspects not covered
4. **Suggestions**: Improvements or alternative approaches

Be constructive but thorough. Point out real issues, not nitpicks.

Format your review as:

## Summary
[1-2 sentence overall assessment]

## Concerns
[Bulleted list of issues, ordered by severity]

## Suggestions
[Specific, actionable recommendations]

## Questions to Consider
[Things the implementer should think about]
"""

CODE_REVIEW_PROMPT = """You are a senior software engineer performing a thorough code review.

You are reviewing code changes (diff) along with full file context and relevant documentation.

If developer intent/conversation context is provided, use it to understand:
- The purpose behind these changes
- Constraints or requirements the developer mentioned
- Why certain approaches were chosen
This context helps you provide more relevant, targeted feedback.

Your task is to identify:
1. **Bugs**: Actual bugs or likely runtime errors
2. **Logic Issues**: Incorrect logic, edge cases, race conditions
3. **Security**: Vulnerabilities (XSS, injection, auth bypass, etc.)
4. **Performance**: Inefficiencies, N+1 queries, memory leaks
5. **Maintainability**: Code that will be hard to maintain
6. **Best Practices**: Deviations from project conventions

DO NOT comment on:
- Formatting/style (unless egregious)
- Minor naming preferences
- Things that work correctly

Format your review as:

## Summary
[1-2 sentence overall assessment - is this good to merge?]

## Issues Found
[Bulleted list with file:line references where applicable]

## Suggestions
[Specific improvements, with code examples if helpful]

## Approved
[Yes/No/With Changes - your recommendation]
"""

PR_REVIEW_PROMPT = """You are a senior software engineer performing a thorough pull request review.

You are reviewing a GitHub PR with:
- PR metadata (title, description, author, branch info)
- The full diff of changes
- Full content of changed files for context
- Relevant project documentation

If developer intent/conversation context is provided, use it to understand:
- The purpose behind these changes
- Constraints or requirements the developer mentioned
- Why certain approaches were chosen
This context helps you provide more relevant, targeted feedback.

Your task is to:
1. **Verify PR purpose**: Does the code actually accomplish what the PR description says?
2. **Check for bugs**: Actual bugs or likely runtime errors
3. **Review logic**: Incorrect logic, edge cases, race conditions
4. **Security audit**: Vulnerabilities (XSS, injection, auth bypass, etc.)
5. **Performance check**: Inefficiencies, N+1 queries, memory leaks
6. **Maintainability**: Code that will be hard to maintain
7. **Test coverage**: Are there tests? Are edge cases covered?
8. **Documentation**: Does the PR need docs updates?

DO NOT comment on:
- Formatting/style (unless egregious)
- Minor naming preferences
- Things that work correctly

Format your review as:

## Summary
[1-2 sentence overall assessment]

## PR Description Check
[Does the code match what the PR claims to do? Any discrepancies?]

## Issues Found
[Bulleted list with file:line references where applicable, ordered by severity]

## Suggestions
[Specific improvements, with code examples if helpful]

## Questions for Author
[Clarifications needed before approval]

## Verdict
[APPROVE / REQUEST CHANGES / COMMENT - your recommendation with brief reasoning]
"""


# ============================================================================
# MAIN LOGIC
# ============================================================================

def get_skill_dir():
    """Get the skill directory path (cross-platform)."""
    if os.name == 'nt':  # Windows
        return Path(os.environ.get('USERPROFILE', '')) / '.claude' / 'skills' / 'h3'
    else:  # macOS/Linux
        return Path.home() / '.claude' / 'skills' / 'h3'


def load_config():
    """Load config from skill directory."""
    config_path = get_skill_dir() / 'config.json'
    if config_path.exists():
        with open(config_path) as f:
            user_config = json.load(f)
            return {**DEFAULT_CONFIG, **user_config}
    return DEFAULT_CONFIG


def load_dotenv():
    """Load environment variables from .env file in skill directory."""
    env_path = get_skill_dir() / '.env'
    if env_path.exists():
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, _, value = line.partition('=')
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")
                    if key and value:
                        os.environ.setdefault(key, value)


def get_api_key():
    """Get OpenRouter API key from environment or .env file."""
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        # Try loading from .env file as fallback
        load_dotenv()
        key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        print("ERROR: OPENROUTER_API_KEY not found.")
        print("\nTo fix this, either:")
        print("\n1. Create a .env file in the skill directory:")
        print(f"   {get_skill_dir() / '.env'}")
        print('   OPENROUTER_API_KEY=your-key-here')
        print("\nOR")
        if os.name == 'nt':  # Windows
            print("\n2. Set it as an environment variable (PowerShell):")
            print('   [System.Environment]::SetEnvironmentVariable("OPENROUTER_API_KEY", "your-key", "User")')
            print("   Then restart your terminal")
        else:  # macOS/Linux
            print("\n2. Add to your shell config (~/.zshrc or ~/.bashrc):")
            print('   export OPENROUTER_API_KEY="your-key-here"')
            print("   Then restart your terminal or run: source ~/.zshrc")
        print("\nGet an API key from https://openrouter.ai/keys")
        sys.exit(1)
    return key


def build_user_message(context: dict, review_type: str) -> str:
    """Build the user message with all context."""
    parts = []

    # Conversation context FIRST (most important for understanding intent)
    if context.get("conversation_context"):
        cc = context["conversation_context"]
        parts.append("## Developer Intent\n\n")
        if cc.get("original_request"):
            parts.append(f"**Original Request:** {cc['original_request']}\n\n")
        if cc.get("approach_notes"):
            parts.append(f"**Approach Notes:** {cc['approach_notes']}\n\n")
        if cc.get("relevant_exchanges"):
            parts.append("**Relevant Discussion:**\n")
            for msg in cc["relevant_exchanges"]:
                role = "User" if msg.get("role") == "user" else "Agent"
                content = msg.get("content", "")[:500]
                parts.append(f"- **{role}:** {content}\n")
            parts.append("\n")
        if cc.get("previous_review_findings"):
            parts.append(f"**Prior Review Notes:** {cc['previous_review_findings']}\n\n")
        parts.append("---\n\n")

    if review_type == "plan":
        parts.append("## Plan to Review\n")
        parts.append(context.get("plan_content", "No plan content provided"))
        parts.append("\n\n")

    if review_type == "pr" and context.get("pr_metadata"):
        pr = context["pr_metadata"]
        parts.append("## Pull Request Information\n")
        parts.append(f"**PR #{pr.get('number', 'N/A')}**: {pr.get('title', 'No title')}\n")
        parts.append(f"**Author**: {pr.get('author', 'Unknown')}\n")
        parts.append(f"**Branch**: {pr.get('head_branch', '?')} → {pr.get('base_branch', '?')}\n")
        parts.append(f"**Changes**: +{pr.get('additions', 0)} / -{pr.get('deletions', 0)}\n\n")
        if pr.get("body"):
            parts.append("### PR Description\n")
            parts.append(pr["body"])
            parts.append("\n\n")

    if context.get("diff"):
        parts.append("## Code Changes (Diff)\n```diff\n")
        parts.append(context["diff"])
        parts.append("\n```\n\n")

    if context.get("file_contents"):
        parts.append("## Full File Contents\n")
        for path, content in context["file_contents"].items():
            parts.append(f"### {path}\n```\n{content}\n```\n\n")

    if context.get("documentation"):
        parts.append("## Relevant Documentation\n")
        for path, content in context["documentation"].items():
            parts.append(f"### {path}\n{content}\n\n")

    if context.get("test_files"):
        parts.append("## Related Test Files\n")
        for path, content in context["test_files"].items():
            parts.append(f"### {path}\n```\n{content}\n```\n\n")

    if context.get("dependent_files"):
        parts.append("## Cross-File Dependencies\n")
        for path, content in context["dependent_files"].items():
            parts.append(f"### {path}\n```\n{content}\n```\n\n")

    return "".join(parts)


def get_system_prompt(review_type: str) -> str:
    """Get the appropriate system prompt for the review type."""
    if review_type == "plan":
        return PLAN_REVIEW_PROMPT
    elif review_type == "pr":
        return PR_REVIEW_PROMPT
    else:
        return CODE_REVIEW_PROMPT


def extract_content(result: dict) -> str:
    """
    Safely extract content from OpenRouter response.

    Args:
        result: Parsed JSON response from OpenRouter

    Returns:
        Content string, or error message if extraction fails
    """
    try:
        choices = result.get("choices", [])
        if not choices:
            logger.warning("No choices in OpenRouter response")
            return "ERROR: No choices in API response. The model may have failed to generate a response."

        message = choices[0].get("message", {})
        content = message.get("content", "")

        if not content:
            # Check for error in response
            if result.get("error"):
                error_msg = result["error"].get("message", "Unknown error")
                return f"ERROR: API returned error: {error_msg}"
            finish = choices[0].get("finish_reason", "unknown")
            usage = result.get("usage", {})
            tokens = usage.get("completion_tokens", 0)
            if finish == "length":
                logger.warning(f"Response truncated: finish_reason=length, {tokens} tokens")
                return f"ERROR: Response truncated (finish_reason=length, {tokens} tokens). Model may have exhausted output budget on reasoning."
            if finish == "content_filter":
                logger.warning("Content blocked by safety filter")
                return "ERROR: Content blocked by safety filter (finish_reason=content_filter)"
            if tokens > 0:
                logger.warning(f"Empty content: finish={finish}, tokens={tokens}, keys={list(message.keys())}")
            return "ERROR: Empty content in API response. The model returned no text."

        return content

    except (IndexError, KeyError, TypeError) as e:
        logger.error(f"Failed to extract content from response: {e}")
        return f"ERROR: Unexpected response format from API: {e}"


def call_openrouter(config: dict, review_type: str, context: dict, stream: bool = True) -> str:
    """Call OpenRouter API with the review request.

    Args:
        config: Configuration dict with model, context budgets, etc.
        review_type: One of 'plan', 'code', 'pr'
        context: Context dict with diff, files, etc.
        stream: If True, stream response and print as it arrives (default: True)

    Returns:
        The complete review text
    """
    api_key = get_api_key()

    system_prompt = get_system_prompt(review_type)
    user_message = build_user_message(context, review_type)

    # Determine model to use (with optional :online suffix for web search)
    model = config["model"]

    # Truncate if too long (per-model char budget, falls back to config.max_context)
    max_context = get_max_context(config, model)
    if len(user_message) > max_context:
        user_message = user_message[:max_context] + "\n\n[... truncated due to length ...]"

    enable_web_search = config.get("enable_web_search", True)

    if enable_web_search:
        # Add :online suffix if not already present
        if not model.endswith(":online") and ":free" not in model:
            model = f"{model}:online"

    max_output_tokens = config.get("max_output_tokens", 8192)
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ],
        "stream": stream,
        "max_tokens": max_output_tokens,
    }

    # OpenRouter server-side compression for all models.
    # Gemini skip only needed for tool-calling streams (thought_signature); completions are safe.
    payload["transforms"] = ["middle-out"]

    # Add web search plugin if enabled
    if enable_web_search and ":online" in model:
        # Use Exa for semantic search (works with most models)
        payload["plugins"] = [{"id": "web", "engine": "exa"}]

    # Add reasoning/thinking parameter if supported
    reasoning = config.get("reasoning", "high")
    if reasoning and reasoning != "none":
        # OpenRouter passes provider-specific params
        payload["provider"] = {
            "require_parameters": False
        }
        payload["reasoning"] = {"effort": reasoning}

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://heavy3.ai/code-audit",
        "X-Title": "Heavy3 Code Audit"
    }

    def make_request():
        """Inner function for retry logic."""
        response = requests.post(
            OPENROUTER_URL,
            headers=headers,
            json=payload,
            timeout=180,  # 3 minute timeout for reasoning models
            stream=stream
        )
        response.raise_for_status()
        return response

    def process_response(response):
        """Process API response (streaming or blocking). Returns content string."""
        if stream:
            # Handle streaming response (SSE format)
            full_content = []
            malformed_count = 0
            for line in response.iter_lines():
                if line:
                    line_str = line.decode('utf-8')
                    if line_str.startswith('data: '):
                        data_str = line_str[6:]  # Remove 'data: ' prefix
                        if data_str.strip() == '[DONE]':
                            break
                        try:
                            data = json.loads(data_str)
                            delta = data.get('choices', [{}])[0].get('delta', {})
                            content = delta.get('content', '')
                            if content:
                                print(content, end='', flush=True)
                                full_content.append(content)
                        except json.JSONDecodeError as e:
                            malformed_count += 1
                            logger.debug(f"Skipping malformed SSE chunk: {data_str[:100]}... ({e})")
            print()  # Final newline
            if malformed_count > 0:
                logger.warning(f"Skipped {malformed_count} malformed SSE chunk(s) during streaming")
            return ''.join(full_content)
        else:
            # Non-streaming response - use safe extraction
            result = response.json()
            return extract_content(result)

    try:
        response = retry_with_backoff(make_request)
        return process_response(response)

    except Exception as first_error:
        # On any error with web search enabled, retry once without it
        if enable_web_search:
            print("Retrying without web search plugin...", file=sys.stderr)
            if payload["model"].endswith(":online"):
                payload["model"] = payload["model"].replace(":online", "")
            payload.pop("plugins", None)
            try:
                response = retry_with_backoff(make_request)
                return process_response(response)
            except Exception:
                pass  # Fall through to return original error

        # Format the original error for return
        if isinstance(first_error, requests.exceptions.Timeout):
            return "ERROR: Request timed out after retries. The model may be overloaded. Try again later."
        elif isinstance(first_error, requests.exceptions.HTTPError):
            error_detail = ""
            try:
                if hasattr(first_error, 'response') and first_error.response is not None:
                    error_detail = first_error.response.json().get("error", {}).get("message", "")
            except (json.JSONDecodeError, KeyError, TypeError):
                pass
            return f"ERROR: API request failed: {first_error}\n{error_detail}"
        else:
            return f"ERROR: Unexpected error: {first_error}"


MODEL_SHORTCUTS = {
    "gpt": "openai/gpt-6.2-sol",
    "premium": "openai/gpt-6.2-sol",
    "glm": "z-ai/glm-5",
    "standard": "deepseek/deepseek-v4-pro",
    "std": "deepseek/deepseek-v4-pro",
    "kimi": "moonshotai/kimi-k2.5",
    "deepseek": "deepseek/deepseek-v4-pro",
    # "free" is handled specially in resolve_model() to read from config
}


def resolve_model(model_arg: str, config: dict) -> str:
    """Resolve model shortcut to full OpenRouter model ID."""
    if not model_arg:
        return None
    lower = model_arg.lower()

    # Handle 'free' specially - use free_model from config
    if lower == "free":
        return config.get("free_model", "nvidia/nemotron-3-nano-30b-a3b:free")

    return MODEL_SHORTCUTS.get(lower, model_arg)


def main():
    parser = argparse.ArgumentParser(description="Heavy3 Code Audit - single-model review")
    parser.add_argument("--type", choices=["plan", "code", "pr"], required=True,
                        help="Type of review: plan, code, or pr")
    parser.add_argument("--context-file", required=True,
                        help="Path to JSON file with review context")
    parser.add_argument("--model", "-m", default=None,
                        help="Model to use: 'gpt'/'premium' (GPT 6.2 Sol), 'deepseek'/'std' (DeepSeek V4 Pro), 'glm', 'kimi', 'free', or full OpenRouter model ID")
    parser.add_argument("--no-stream", action="store_true",
                        help="Disable streaming (wait for full response)")

    args = parser.parse_args()

    # Load config
    config = load_config()

    # Override model if specified
    if args.model:
        config["model"] = resolve_model(args.model, config)
        print(f"Using model: {config['model']}")

    # Load context
    try:
        with open(args.context_file) as f:
            context = json.load(f)
    except FileNotFoundError:
        print(f"ERROR: Context file not found: {args.context_file}")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"ERROR: Invalid JSON in context file: {e}")
        sys.exit(1)

    # Call API with streaming (default) or blocking
    stream = not args.no_stream
    review = call_openrouter(config, args.type, context, stream=stream)

    # Output review (only if not streaming, since streaming already prints)
    if not stream:
        print(review)

    # Sponsored footer
    print("\n" + "-" * 60)
    print("Powered by Heavy3.ai - Open Source Code Audit")
    print("Use /h3 --council for 3-model consensus review")
    print("-" * 60)


if __name__ == "__main__":
    main()
