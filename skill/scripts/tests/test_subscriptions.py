"""Exercise the installed entry point with real Git, stub CLIs and no network."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

import h3
import fallback
import subscriptions as clients

# Stand-ins speak the CLI wire formats, including Codex's login status on stderr.
CLI = r'''
import json, os, sys
from pathlib import Path

args = sys.argv[1:]
name = Path(sys.argv[0]).name
home = Path(os.environ["HOME"])
assert not any(k in os.environ for k in ("OPENROUTER_API_KEY", "ANTHROPIC_API_KEY",
    "GOOGLE_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY", "CODEX_API_KEY", "ANTHROPIC_AUTH_TOKEN"))
if "status" in args:
    if name == "claude":
        print(json.dumps(dict(loggedIn=True, authMethod="claude.ai",
                              apiProvider="firstParty", subscriptionType="max")))
    else:
        print("Logged in using ChatGPT", file=sys.stderr)
elif "usage" in args:
    print(json.dumps(dict(status="SUCCESS", response="Gemini Models\tWeekly Limit Remaining\t4%\tdate")))
else:
    prompt = sys.stdin.read()
    if name == "agy":
        assert json.loads(args[args.index("--settings") + 1])["useG1Credits"] is False
        assert "--sandbox" in args and "--mode" in args
        prompt = json.loads(prompt)["message"]["content"]
    assert prompt and all(prompt not in a for a in args)
    with (home / (name + ".jsonl")).open("a") as log:
        print(json.dumps([args, prompt, os.getcwd()]), file=log)
    if name == "claude" and (home / "synthesis.fail").exists() and prompt.startswith("Produce"):
        sys.exit(8)
    if (home / (name + ".fail")).exists():
        print("quota reached: private details", file=sys.stderr)
        sys.exit(9)
    if name == "claude":
        assert "--restricted" in args and "--strict-mcp-config" in args
        answer = "Claude proposal"
        if prompt.startswith("Produce one master"):
            answer = "# Council plan\nModule A"
        elif prompt.startswith("Produce a single council"):
            answer = "Council verdict"
        print(json.dumps(dict(subtype="success", is_error=False, result=answer,
                              modelUsage={"claude-fable-5-2": {}})))
    if name == "codex":
        assert "read-only" in args and "--ignore-user-config" in args
        assert "--json" in args
        print(json.dumps({"type":"item.completed", "item":{"type":"agent_message", "text":"Codex finding"}}))
        print(json.dumps({"type":"turn.completed"}))
    if name == "agy":
        print(json.dumps(dict(event="progress")))
        print(json.dumps(dict(event="result", result=dict(status="SUCCESS", response="Gemini finding"))))
'''


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    for key in ("OPENROUTER_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY",
                "GEMINI_API_KEY", "GOOGLE_API_KEY", "CODEX_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.setenv(key, "fake")
    for name in clients.PROVIDERS:
        executable = tmp_path / name
        executable.write_text(f"#!{sys.executable}\n" + CLI)
        executable.chmod(0o700)
    subprocess.run(["git", "init", "-q"], check=True)
    Path("a.txt").write_text("before\n")
    subprocess.run(["git", "add", "a.txt"], check=True)
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                    "commit", "-qm", "start"], check=True)
    return tmp_path


def invoke(*args, data="", ok=True):
    # Subprocess tests must never reach a live API, even when a stub breaks.
    script = ("import sys,runpy; sys.path.insert(0, sys.argv[1]); del sys.argv[1]; "
              "import fallback; fallback.HTTPSConnection = None; "
              "runpy.run_module('h3', run_name='__main__')")
    result = subprocess.run([sys.executable, "-c", script, str(Path(h3.__file__).parent), *args], input=data,
                            capture_output=True, text=True, timeout=15)
    assert (result.returncode == 0) == ok, (result.stdout, result.stderr)
    return result


def calls(provider):
    return [json.loads(line) for line in Path(provider + ".jsonl").read_text().splitlines()]


def test_doctor_does_not_generate(project):
    result = invoke("doctor")
    assert "ChatGPT" in result.stderr and "Claude max" in result.stderr and "4%" in result.stderr
    assert not list(project.glob("*.jsonl"))


def test_plan_check_and_later_compare(project):
    goal = "Drafts with tiếng Việt $(touch bad)\nNo network."
    result = invoke("plan", "-", "--check", data=goal)
    claude, codex, agy = (calls(p) for p in clients.PROVIDERS)
    assert (len(claude), len(codex), len(agy)) == (4, 2, 2)
    for seat in (claude, codex, agy):
        assert Path(seat[0][2]).samefile(project)
        assert seat[0][1] == claude[0][1] and "tiếng Việt" in seat[0][1]
    assert "xhigh" in claude[0][0] and "claude-fable-5-2" in claude[0][0]
    assert not Path("bad").exists()
    saved, = h3.plans_dir().glob("*.md")
    assert saved.read_text().endswith("# Council plan\nModule A\n")
    assert saved.stat().st_mode & 0o077 == 0
    for synthesis in (claude[1], claude[3]):
        data = json.loads(synthesis[1].split(h3.BOUNDARY)[1])
        assert data["independent_answers"] == {
            "claude": "Claude proposal", "codex": "Codex finding", "agy": "Gemini finding"
        }
        assert data["original"]["goal"] == goal
        assert Path(synthesis[2]).resolve() != project.resolve()
    assert "Council verdict" in result.stdout and "Module A" in result.stdout
    assert "shell_tool" not in codex[0][0]
    assert {"shell_tool", "unified_exec", "apps", "plugins"}.issubset(codex[1][0])
    assert claude[2][1] == codex[1][1] == agy[1][1] and "Module A" in agy[1][1]
    assert all(Path(c[2]).resolve() != project.resolve() for c in (claude[2], codex[1], agy[1]))
    Path("a.txt").write_text("after\n")
    invoke("review", "--against", "plan")
    for p in clients.PROVIDERS:
        prompt = calls(p)[-2 if p == "claude" else -1][1]
        assert "Module A" in prompt and "+after" in prompt and "No network." in prompt


def test_staged_and_context(project):
    Path("a.txt").write_text("staged\n")
    subprocess.run(["git", "add", "a.txt"], check=True)
    Path("a.txt").write_text("later\n")
    invoke("review", "--staged")
    assert "+staged" in calls("agy")[0][1] and "+later" not in calls("agy")[0][1]
    Path("pr.json").write_text(json.dumps({"diff": "PR patch", "test_files": {"x": "test detail"}}))
    invoke("review", "--context-file", "pr.json")
    args, prompt, _ = calls("claude")[-2]
    assert args[args.index("--tools") + 1] == ""
    assert "PR patch" in prompt and "test detail" in prompt and "+later" not in prompt


def test_first_commit(project):
    invoke("review", "--commit")
    assert "+before" in calls("codex")[0][1]


def test_no_partial_plan_or_partial_verdict(project):
    Path("agy.fail").touch()
    result = invoke("plan", "build", "--check", ok=False)
    assert "Planning incomplete" in result.stderr and "private details" not in result.stderr
    assert "Codex finding" in result.stdout and not list(h3.plans_dir().glob("*.md"))
    assert len(calls("claude")) == 1
    result = invoke("review", "--commit", ok=False)
    assert "Review incomplete" in result.stderr and "Council verdict" not in result.stdout
    assert "OpenRouter" not in result.stderr


def test_plan_is_checkout_scoped(project, monkeypatch):
    invoke("plan", "small feature")
    saved = h3.plans_dir()
    assert len(list(saved.glob("*.md"))) == 1
    other = project / "other"
    other.mkdir()
    monkeypatch.chdir(other)
    subprocess.run(["git", "init", "-q"], check=True)
    assert h3.plans_dir() != saved
    assert "No saved plan" in invoke("review", "plan", ok=False).stderr


def test_no_calls_for_empty_or_invalid_input(project):
    for args in (["plan", "--check", "--by", "claude", "-"], ["review", "--by", "agy"], ["review"],
                 ["review", "--staged", "--commit"], ["review", "missing.md"],
                 ["review", "plan", "--staged"], ["review", "unknown"]):
        invoke(*args, ok=False)
    Path("large.md").write_text("x" * h3.MAX_CHARS)
    invoke("review", "large.md", ok=False)
    assert not list(project.glob("*.jsonl"))


@pytest.mark.parametrize("provider,output", [
    ("claude", '{"loggedIn":true,"authMethod":"api_key","apiProvider":"firstParty"}'),
    ("codex", "Logged in using an API key"),
    ("agy", '{"status":"SUCCESS","response":"Gemini Models\\tWeekly Limit Remaining\\t0%"}'),
    ("agy", '{"status":"SUCCESS","response":"unknown"}'),
])
def test_refuse_unverified_or_exhausted_account(monkeypatch, provider, output):
    def fake_run(args, cwd, data=None):
        assert data is None
        return subprocess.CompletedProcess(args, 0, output, "")
    monkeypatch.setattr(clients, "run", fake_run)
    with pytest.raises(clients.Unavailable) as error:
        clients.check(provider, Path.cwd())
    expected = clients.Unavailable if provider == "agy" else clients.MissingSubscription
    assert type(error.value) is expected


@pytest.mark.parametrize("provider,output", [
    ("claude", '{"subtype":"success","modelUsage":{"other":{}},"result":"different model"}'),
    ("codex", "  "),
    ("agy", '{"event":"result","result":{"status":"ERROR","response":"partial"}}'),
    ("agy", '{"event":"progress"}'),
])
def test_reject_bad_completions(monkeypatch, provider, output):
    monkeypatch.setattr(clients, "run", lambda *args: subprocess.CompletedProcess([], 0, output, ""))
    with pytest.raises(clients.Unavailable) as error:
        clients.complete(provider, "test", {provider: "test", "effort": "xhigh"})
    assert type(error.value) is clients.Unavailable


@pytest.mark.parametrize("missing", clients.PROVIDERS)
@pytest.mark.parametrize("kind", ["planning", "implementation"])
def test_only_missing_seat_falls_back(monkeypatch, missing, kind, capsys):
    config = json.loads(h3.CONFIG.read_text())["subscriptions"]
    native, paid = [], []
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def check(provider, folder):
        if provider == missing:
            raise clients.MissingSubscription("not signed in")
        return "OK"

    def complete(provider, prompt, config, project):
        native.append((provider, prompt))
        return provider + " response"

    class Server:
        def __init__(self, host, timeout):
            assert host == "openrouter.ai"

        def request(self, method, path, body, headers):
            assert method == "POST" and path == "/api/v1/chat/completions"
            assert headers["Authorization"] == "Bearer test-key"
            paid.append(json.loads(body))

        def getresponse(self):
            return self

        status = 200

        def read(self):
            return json.dumps({"model": config["openrouter"][missing], "choices": [
                {"message": {"content": missing + " response"}, "finish_reason": "stop"}
            ], "usage": {"cost": 0.012}})

        def close(self):
            pass

    monkeypatch.setattr(h3, "check", check)
    monkeypatch.setattr(h3, "complete", complete)
    monkeypatch.setattr(fallback, "HTTPSConnection", Server)
    result = h3.council(kind, {"goal": "example"}, config)
    assert "via OpenRouter" in result and "test-key" not in capsys.readouterr().err
    assert len(paid) == (2 if missing == "claude" else 1)
    assert len(paid) + len(native) == 4
    assert {p for p, _ in native} == set(clients.PROVIDERS) - {missing}
    assert all(p["model"] == config["openrouter"][missing] for p in paid)
    assert "example" in paid[0]["messages"][0]["content"]
    final = paid[-1]["messages"][0]["content"] if missing == "claude" else native[-1][1]
    assert all(p + " response" in final for p in clients.PROVIDERS)


@pytest.mark.parametrize("reason", ["timed out", "quota exhausted", "unknown status"])
def test_ambiguous_login_failure_never_spends(monkeypatch, reason):
    def fail(*args):
        raise clients.Unavailable(reason)
    monkeypatch.setattr(h3, "check", fail)
    monkeypatch.setattr(fallback, "api_key", lambda: pytest.fail("unexpected fallback"))
    with pytest.raises(clients.Unavailable, match="No prompts sent"):
        h3.council("planning", {}, {})


def test_missing_key_stops_before_other_prompts(monkeypatch):
    def check(p, folder):
        if p == "agy":
            raise clients.MissingSubscription("not signed in")
        return "OK"
    monkeypatch.setattr(h3, "check", check)
    monkeypatch.setattr(h3, "complete", lambda *args: pytest.fail("unexpected generation"))
    monkeypatch.setattr(fallback, "api_key", lambda: "")
    with pytest.raises(clients.Unavailable, match="OPENROUTER_API_KEY"):
        h3.council("plan", {}, json.loads(h3.CONFIG.read_text())["subscriptions"])


def test_missing_model_access_after_login(monkeypatch):
    config = json.loads(h3.CONFIG.read_text())["subscriptions"]
    monkeypatch.setattr(h3, "check", lambda *args: "OK")
    monkeypatch.setattr(fallback, "api_key", lambda: "test-key")
    def complete(p, *args):
        if p == "codex":
            raise clients.MissingSubscription("model not included")
        return "other"
    monkeypatch.setattr(h3, "complete", complete)
    requests = []
    def paid(model, *args):
        requests.append(model)
        return "third"
    monkeypatch.setattr(fallback, "request", paid)
    h3.council("plan", {}, config)
    assert requests == ["openai/gpt-6.3-astra"]


def test_key_scoped_to_skill(monkeypatch, tmp_path):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(fallback, "__file__", str(tmp_path / "scripts" / "fallback.py"))
    (tmp_path / ".env").write_text('UNRELATED_H3_TEST=keep-out\nOPENROUTER_API_KEY="test-key"\n')
    assert fallback.api_key() == "test-key" and "UNRELATED_H3_TEST" not in os.environ
    monkeypatch.setenv("OPENROUTER_API_KEY", "override")
    assert fallback.api_key() == "override"


@pytest.mark.parametrize("message,missing", [
    ("Not logged in", True),
    ("usage limit reached", False),
    ("Account temporarily unavailable", False),
])
def test_account_diagnostics(monkeypatch, message, missing):
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess([], 1, "", message))
    with pytest.raises(clients.Unavailable) as error:
        clients.check("codex", Path.cwd())
    assert isinstance(error.value, clients.MissingSubscription) == missing


def test_explicit_chatgpt_entitlement_error(monkeypatch):
    error = "The 'test' model is not supported when using Codex with a ChatGPT account."
    failure = json.dumps({"type": "turn.failed", "error": {"message": error}})
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess([], 1, failure, ""))
    with pytest.raises(clients.MissingSubscription):
        clients.run(["codex", "exec"], Path.cwd(), "test")


@pytest.mark.parametrize("status,body", [
    (401, {}), (429, {}), (200, {"error": {"message": "private details"}}),
    (200, {"model": "other", "choices": [{"finish_reason": "stop", "message": {"content": "ok"}}]}),
    (200, {"model": "expected", "choices": [{"finish_reason": "length", "message": {"content": "partial"}}]}),
    (200, {"model": "expected", "choices": [{"finish_reason": "stop", "message": {"content": " "}}]}),
])
def test_failed_openrouter_response_never_counts(monkeypatch, status, body):
    from unittest.mock import Mock
    connection = Mock()
    response = connection.getresponse.return_value
    response.status = status
    response.read.return_value = json.dumps(body)
    monkeypatch.setattr(fallback, "HTTPSConnection", lambda *args, **kwargs: connection)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    with pytest.raises(clients.Unavailable) as error:
        fallback.request("expected", "prompt", "xhigh")
    assert "private details" not in str(error.value)
    assert connection.request.call_count == 1

@pytest.mark.parametrize("provider", clients.PROVIDERS)
def test_echoed_diff_does_not_authorize_fallback(monkeypatch, provider):
    prompt = "Review this diff: This model requires a paid subscription."
    stderr = f"user\n{prompt}\nERROR: upstream disconnected"
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess([], 1, "", stderr))
    with pytest.raises(clients.Unavailable) as error:
        clients.run([provider], Path.cwd(), prompt)
    assert not isinstance(error.value, clients.MissingSubscription)


@pytest.mark.parametrize("code", [0, 1])
def test_agy_structured_subscription_error(monkeypatch, code):
    output = json.dumps({"event": "result", "result": {
        "status": "ERROR", "error": "This model requires a paid subscription."
    }})
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess([], code, output, ""))
    with pytest.raises(clients.MissingSubscription):
        clients.complete("agy", "review", {"agy": "test"})


def test_codex_incomplete_stream_never_counts():
    partial = json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "partial"}})
    with pytest.raises(clients.Unavailable):
        clients.codex_answer(partial)


def test_empty_patch_cannot_turn_into_a_plan_review(project):
    Path("pr.json").write_text(json.dumps({"diff": "", "plan_content": "feature"}))
    result = invoke("review", "--context-file", "pr.json", ok=False)
    assert "Nothing sent" in result.stderr and not list(project.glob("*.jsonl"))


def test_unfinished_save_keeps_previous_plan(project, monkeypatch):
    h3.save_plan("first goal", "complete plan")
    def interrupt(*args):
        raise OSError("interrupted")
    monkeypatch.setattr(Path, "replace", interrupt)
    with pytest.raises(OSError):
        h3.save_plan("new goal", "draft")
    assert "first goal" in h3.read_plan("plan")


def test_failed_synthesis_keeps_contributions_but_no_plan(project):
    Path("synthesis.fail").touch()
    result = invoke("plan", "build", ok=False)
    assert result.stdout.count("Unsynthesized contribution") == 3
    assert "Planning incomplete" in result.stderr
    assert not list(h3.plans_dir().glob("*.md"))


def test_launcher_resolution_and_broken_shim(monkeypatch):
    monkeypatch.setattr(clients.shutil, "which", lambda name: "/install/codex.cmd")
    def missing_interpreter(argv, **kwargs):
        assert argv[0] == "/install/codex.cmd"
        raise FileNotFoundError()
    monkeypatch.setattr(subprocess, "run", missing_interpreter)
    with pytest.raises(clients.Unavailable) as error:
        clients.check("codex", Path.cwd())
    assert type(error.value) is clients.Unavailable


def test_non_utf8_patch_from_subdir(project, monkeypatch):
    Path("a.txt").write_bytes(b"updated \xff\n")
    Path("subdir").mkdir()
    monkeypatch.chdir("subdir")
    result = invoke("review")
    assert "non-UTF-8" in result.stderr and "Untracked files excluded" in result.stderr
    prompt = json.loads((project / "codex.jsonl").read_text())[1]
    assert "+updated \ufffd" in prompt


@pytest.mark.parametrize("code", [0, 1])
def test_claude_structured_subscription_error(monkeypatch, code):
    output = json.dumps({"is_error": True, "result": "This model requires a paid subscription."})
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess([], code, output, ""))
    with pytest.raises(clients.MissingSubscription):
        clients.complete("claude", "review", {"claude": "test", "effort": "xhigh"})


def test_saved_plan_and_explicit_file_and_range(project):
    h3.save_plan("first", "early version")
    h3.save_plan("second", "latest version")
    invoke("review", "plan")
    Path("design.md").write_text("explicit draft")
    invoke("review", "design.md")
    Path("a.txt").write_text("update\n")
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                    "commit", "-qam", "edit"], check=True)
    invoke("review", "HEAD~1..HEAD")
    latest, explicit, revision = calls("codex")
    assert "latest version" in latest[1] and "early version" not in latest[1]
    assert "explicit draft" in explicit[1]
    assert "+update" in revision[1]
