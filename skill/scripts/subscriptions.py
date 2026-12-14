"""Run the user's signed-in CLIs without importing the OpenRouter client or .env."""

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

# Keep CLI login discovery, but never inherit API credentials, provider overrides
# or nested session settings. Each native client owns its own credentials.
ENV_NAMES = (
    "HOME", "PATH", "USER", "LOGNAME", "LANG", "LC_ALL", "TMPDIR", "TEMP", "TMP",
    "SYSTEMROOT", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PATHEXT",
    "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
    "CODEX_HOME", "CLAUDE_CONFIG_DIR",
)
AGY_SETTINGS = json.dumps({
    "useG1Credits": False, "modelProvider": "",
    "permissions": {"deny": ["command(*)", "unsandboxed(*)", "read_file(*)",
                             "write_file(*)", "mcp(*)", "read_url(*)",
                             "execute_url(*)", "download_url(*)"]},
})
CLAUDE = ["claude", "--restricted", "--strict-mcp-config"]
CODEX_AUTH = ["-c", 'model_provider="openai"', "-c", 'forced_login_method="chatgpt"']
AGY = ["agy", "--settings", AGY_SETTINGS]
PROVIDERS = ("claude", "codex", "agy")


class Unavailable(RuntimeError):
    """A CLI failed, had no usable answer, or could not verify account access."""


def run(argv, folder, data=None):
    env = {key: os.environ[key] for key in ENV_NAMES if key in os.environ}
    try:
        result = subprocess.run(
            argv, input=data or "", capture_output=True, encoding="utf-8",
            env=env, cwd=folder, timeout=900 if data else 45,
        )
    except subprocess.TimeoutExpired as exc:
        raise Unavailable("timed out") from exc
    except (OSError, UnicodeError) as exc:
        raise Unavailable(f"unable to run {argv[0]} ({type(exc).__name__})") from exc
    if result.returncode:
        # CLI diagnostics may contain prompts, usernames or credentials.
        detail = result.stderr + result.stdout
        if re.search(r'quota|usage limit|rate.limit|out of credits|limit reached', detail, re.I):
            raise Unavailable("usage limit reached, check quota before retrying")
        raise Unavailable(f"exit {result.returncode}, check login, model access and CLI version")
    return result


def envelope(text):
    try:
        value = json.loads(text)
    except ValueError:
        value = None
    if not isinstance(value, dict):
        raise Unavailable("unexpected CLI response")
    return value


def check(provider, folder):
    if provider == "claude":
        info = envelope(run(CLAUDE + ["auth", "status", "--json"], folder).stdout)
        if (info.get("loggedIn") is not True or info.get("authMethod") != "claude.ai"
                or info.get("apiProvider") != "firstParty"
                or info.get("subscriptionType") not in ("max", "ultra", "pro", "team", "enterprise")):
            raise Unavailable("sign in with a Claude subscription using claude auth login")
        return "Claude " + info["subscriptionType"]
    if provider == "codex":
        result = run(["codex", *CODEX_AUTH, "login", "status"], folder)
        if "Logged in using ChatGPT" not in result.stdout + result.stderr:
            raise Unavailable("sign in with ChatGPT using codex login")
        return "ChatGPT login"
    if provider != "agy":
        raise Unavailable("unknown provider")
    reply = envelope(run(AGY + ["usage", "--json"], folder).stdout)
    limits = re.findall(r"^Gemini Models\t([^\t\n]+)\t(\d+%)", str(reply.get("response")), re.M)
    if reply.get("status") != "SUCCESS" or not limits:
        raise Unavailable("check agy login and agy usage for Google account quotas")
    if any(value == "0%" for _, value in limits):
        raise Unavailable("Gemini quota exhausted, see agy usage for reset times")
    return "Google account, " + ", ".join(f"{label} {value}" for label, value in limits)


def complete(provider, prompt, config, project=None):
    """Only the planner can inspect the project. Reviews use the same supplied evidence."""
    with tempfile.TemporaryDirectory(prefix="h3-") as empty:
        folder = Path(empty)
        check(provider, folder)
        model = config[provider]
        if provider == "claude":
            args = [*CLAUDE, "-p", "--model", model, "--effort", config["effort"],
                    "--no-session-persistence", "--disable-slash-commands",
                    "--permission-mode", "dontAsk", "--output-format", "json",
                    "--tools", "Read,Glob,Grep" if project else ""]
            reply = envelope(run(args, project or folder, prompt).stdout)
            if reply.get("is_error") or reply.get("subtype") != "success":
                raise Unavailable("Claude did not finish, check plan limits and model access")
            used = reply.get("modelUsage") or {}
            if not isinstance(used, dict) or not any(key.split("[")[0] == model for key in used):
                raise Unavailable(f"could not verify requested Claude model {model}")
            answer = reply.get("result")
        elif provider == "codex":
            args = ["codex", "exec", *CODEX_AUTH, "--ignore-user-config", "--ephemeral",
                    "--skip-git-repo-check", "--sandbox", "read-only", "--color", "never",
                    "-m", model, "-c", f'model_reasoning_effort="{config["effort"]}"', "-"]
            answer = run(args, folder, prompt).stdout
        else:
            args = [*AGY, "--model", model, "--mode", "plan", "--sandbox",
                    "--disable-slash-commands", "--input-format", "stream-json",
                    "--output-format", "stream-json"]
            data = json.dumps({"event": "user", "message": {"content": prompt}}) + "\n"
            reply = None
            for line in run(args, folder, data).stdout.splitlines():
                if line.strip():
                    event = envelope(line)
                    if event.get("event") == "result":
                        reply = event.get("result")
            if not isinstance(reply, dict) or reply.get("status") != "SUCCESS":
                raise Unavailable("agy did not finish, check agy usage and model access")
            answer = reply.get("response")
        if not isinstance(answer, str) or not answer.strip():
            raise Unavailable("empty reply")
        return answer.strip()
