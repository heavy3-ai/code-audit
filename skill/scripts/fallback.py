"""OpenRouter transport for a council seat without subscription access."""

import json
import os
import sys
from http.client import HTTPSConnection, HTTPException
from pathlib import Path

from subscriptions import Unavailable


def api_key():
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if key:
        return key
    path = Path(__file__).resolve().parents[1] / ".env"
    try:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() == "OPENROUTER_API_KEY":
                return value.strip().strip("\"'")
    except (OSError, UnicodeError):
        pass
    return ""


def request(model, prompt, effort):
    key = api_key()
    if not key:
        raise Unavailable("OpenRouter fallback requires OPENROUTER_API_KEY")
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "reasoning": {"effort": effort, "exclude": True},
        "max_tokens": 32768,
        "stream": False,
    }
    # One request. Never follow redirects with credentials, or replay a charge.
    conn = HTTPSConnection("openrouter.ai", timeout=600)
    try:
        conn.request("POST", "/api/v1/chat/completions", json.dumps(payload), {
            "Authorization": f"Bearer {key}", "Content-Type": "application/json",
            "X-Title": "Heavy3 Code Audit",
        })
        response = conn.getresponse()
        if response.status != 200:
            raise Unavailable(f"OpenRouter HTTP {response.status} for {model}")
        data = json.loads(response.read())
        choice = data["choices"][0]
        if data.get("error") or data.get("model") != model or choice["finish_reason"] != "stop":
            raise Unavailable(f"OpenRouter did not complete with {model}")
        text = choice["message"]["content"]
        if not isinstance(text, str) or not text.strip():
            raise Unavailable("OpenRouter returned no text")
        cost = (data.get("usage") or {}).get("cost")
        if isinstance(cost, (int, float)):
            print(f"OpenRouter {model} reported ${cost:.5f}", file=sys.stderr)
        return text.strip()
    except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        raise Unavailable(f"OpenRouter request or response failed for {model}") from exc
    finally:
        conn.close()
