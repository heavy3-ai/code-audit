"""Run the user's signed-in CLIs without importing the OpenRouter client or .env."""

import json
import os
import re
import shutil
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


class MissingSubscription(Unavailable):
    """No native account access. Only this failure permits paid fallback."""


def subscription_denied(detail):
    # Account errors only. A temporary outage or a malformed response must
    # never authorize a second, billable request.
    return re.search(
        r"model is not (?:included|available|supported) (?:in|on|for|with) "
        r"(?:your|this) (?:plan|subscription|chatgpt account)|"
        r"your (?:plan|subscription) does not include (?:this|the) model|"
        r"model is not supported when using codex with a chatgpt account|"
        r"this model requires (?:a |an )?(?:paid |max |pro |ultra )+subscription",
        detail, re.I,
    )


def run(argv, folder, data=None):
    env = {key: os.environ[key] for key in ENV_NAMES if key in os.environ}
    # Resolve npm .cmd launchers on Windows. A broken installed launcher
    # (e.g. its interpreter is missing) is not evidence of missing access.
    executable = shutil.which(argv[0])
    try:
        result = subprocess.run(
            [executable or argv[0], *argv[1:]], input=data or "", capture_output=True, encoding="utf-8",
            env=env, cwd=folder, timeout=900 if data else 45,
        )
    except FileNotFoundError as exc:
        if data is None and executable is None:
            raise MissingSubscription(f"{argv[0]} CLI missing") from exc
        raise Unavailable(f"could not start installed {argv[0]} CLI") from exc
    except subprocess.TimeoutExpired as exc:
        raise Unavailable("timed out") from exc
    except (OSError, UnicodeError) as exc:
        raise Unavailable(f"unable to run {argv[0]} ({type(exc).__name__})") from exc
    if result.returncode:
        # Never infer billing permission from stderr that can echo source,
        # prompts or generated text. Only login checks have no user payload.
        if data is None:
            detail = result.stderr + result.stdout
            reject_quota(detail)
            if re.search(
                r'not (?:logged|signed) in|no active (?:subscription|account)|'
                r'please (?:log|sign) in|authentication required|"loggedIn"\s*:\s*false',
                detail, re.I,
            ):
                raise MissingSubscription("no subscription login")
        else:
            check_generation_error(argv[0], result.stdout)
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


def reject_quota(detail):
    if re.search(r'quota (exceeded|exhausted|reached)|usage limit|rate.limit|'
                 r'out of (credits|quota)|limit reached', detail, re.I):
        raise Unavailable("usage limit reached, check quota before retrying")


def check_generation_error(provider, output):
    """Only explicit errors in the native client's final result can change routing."""
    if not output.strip():
        return
    if provider == "claude":
        reply = envelope(output)
        if reply.get("is_error") is not True:
            return
        detail = reply.get("result")
    else:
        final = envelope(output.rstrip().splitlines()[-1])
        if provider == "agy":
            reply = final.get("result")
            if final.get("event") != "result" or not isinstance(reply, dict) or reply.get("status") != "ERROR":
                return
            detail = reply.get("error")
        elif final.get("type") == "turn.failed":
            detail = final.get("error")
        elif final.get("type") == "error":
            detail = final.get("message")
        else:
            return
    if isinstance(detail, dict):
        detail = detail.get("message")
    if isinstance(detail, str):
        reject_quota(detail)
        if subscription_denied(detail):
            raise MissingSubscription("selected model unavailable on this plan")
    raise Unavailable(f"{provider} did not complete the request")


def codex_answer(output):
    answer = None
    completed = False
    for line in output.splitlines():
        if not line.strip():
            continue
        event = envelope(line)
        if event.get("type") == "turn.failed":
            raise Unavailable("Codex turn failed")
        if event.get("type") == "turn.completed":
            completed = True
        item = event.get("item")
        if (event.get("type") == "item.completed" and isinstance(item, dict)
                and item.get("type") == "agent_message"):
            answer = item.get("text")
    if not completed:
        raise Unavailable("Codex did not finish")
    return answer


def check(provider, folder):
    if provider == "claude":
        info = envelope(run(CLAUDE + ["auth", "status", "--json"], folder).stdout)
        if (info.get("loggedIn") is False or info.get("authMethod") in ("api_key", "apiKey")
                or info.get("subscriptionType") == "free"):
            raise MissingSubscription("no Claude subscription login")
        if (info.get("loggedIn") is not True or info.get("authMethod") != "claude.ai"
                or info.get("apiProvider") != "firstParty"
                or info.get("subscriptionType") not in ("max", "ultra", "pro", "team", "enterprise")):
            raise Unavailable("sign in with a Claude subscription using claude auth login")
        return "Claude " + info["subscriptionType"]
    if provider == "codex":
        result = run(["codex", *CODEX_AUTH, "login", "status"], folder)
        status = result.stdout + result.stderr
        if re.search("not logged in|logged in using an? API key", status, re.I):
            raise MissingSubscription("no ChatGPT subscription login")
        if "Logged in using ChatGPT" not in status:
            raise Unavailable("sign in with ChatGPT using codex login")
        return "ChatGPT login"
    if provider != "agy":
        raise Unavailable("unknown provider")
    reply = envelope(run(AGY + ["usage", "--json"], folder).stdout)
    if reply.get("status") == "ERROR" and re.search(
            r"not signed in|not logged in|no active subscription", str(reply.get("error")), re.I):
        raise MissingSubscription("no Google subscription login")
    limits = re.findall(r"^Gemini Models\t([^\t\n]+)\t(\d+%)", str(reply.get("response")), re.M)
    if reply.get("status") != "SUCCESS" or not limits:
        raise Unavailable("check agy login and agy usage for Google account quotas")
    if any(value == "0%" for _, value in limits):
        raise Unavailable("Gemini quota exhausted, see agy usage for reset times")
    return "Google account, " + ", ".join(f"{label} {value}" for label, value in limits)


def complete(provider, prompt, config, project=None):
    """Run a preflighted native seat. File access is for planning only."""
    with tempfile.TemporaryDirectory(prefix="h3-") as empty:
        folder = Path(empty)
        model = config[provider]
        if provider == "claude":
            args = [*CLAUDE, "-p", "--model", model, "--effort", config["effort"],
                    "--no-session-persistence", "--disable-slash-commands",
                    "--permission-mode", "dontAsk", "--output-format", "json",
                    "--tools", "Read,Glob,Grep" if project else ""]
            output = run(args, project or folder, prompt).stdout
            check_generation_error(provider, output)
            reply = envelope(output)
            if reply.get("is_error") or reply.get("subtype") != "success":
                raise Unavailable("Claude did not finish, check plan limits and model access")
            used = reply.get("modelUsage") or {}
            if not isinstance(used, dict) or not any(key.split("[")[0] == model for key in used):
                raise Unavailable(f"could not verify requested Claude model {model}")
            answer = reply.get("result")
        elif provider == "codex":
            args = ["codex", "exec", "--json", *CODEX_AUTH, "--ignore-user-config", "--ephemeral",
                    "--skip-git-repo-check", "--sandbox", "read-only", "--color", "never",
                    "-m", model, "-c", f'model_reasoning_effort="{config["effort"]}"', "-"]
            if project is None:
                # A review consumes untrusted patches. Read-only alone still
                # allows local reads via shell commands.
                args[-1:-1] = ["--disable", "shell_tool", "--disable", "unified_exec",
                               "--disable", "apps", "--disable", "plugins",
                               "--disable", "multi_agent", "-c", 'web_search="disabled"']
            output = run(args, project or folder, prompt).stdout
            check_generation_error(provider, output)
            answer = codex_answer(output)
        else:
            settings = json.loads(AGY_SETTINGS)
            if project:
                settings["permissions"]["deny"].remove("read_file(*)")
            args = ["agy", "--settings", json.dumps(settings), "--model", model, "--mode", "plan", "--sandbox",
                    "--disable-slash-commands", "--input-format", "stream-json",
                    "--output-format", "stream-json"]
            data = json.dumps({"event": "user", "message": {"content": prompt}}) + "\n"
            reply = None
            output = run(args, project or folder, data).stdout
            check_generation_error(provider, output)
            for line in output.splitlines():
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
