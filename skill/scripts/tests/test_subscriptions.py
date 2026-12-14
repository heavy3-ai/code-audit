"""Exercise the installed entry point with real Git, stub CLIs and no network."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

import h3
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
    (home / (name + ".json")).write_text(json.dumps([args, prompt, os.getcwd()]))
    if (home / (name + ".fail")).exists():
        print("quota reached: private details", file=sys.stderr)
        sys.exit(9)
    if name == "claude":
        assert "--restricted" in args and "--strict-mcp-config" in args
        print(json.dumps(dict(subtype="success", is_error=False, result="# Draft\nModule A",
                              modelUsage={"claude-fable-5-2": {}})))
    if name == "codex":
        assert "read-only" in args and "--ignore-user-config" in args
        print("Codex finding")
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
    result = subprocess.run([sys.executable, h3.__file__, *args], input=data,
                            capture_output=True, text=True, timeout=15)
    assert (result.returncode == 0) == ok, (result.stdout, result.stderr)
    return result


def call(provider):
    return json.loads(Path(provider + ".json").read_text())


def test_doctor_does_not_generate(project):
    result = invoke("doctor")
    assert "ChatGPT" in result.stdout and "Claude max" in result.stdout and "4%" in result.stdout
    assert not list(project.glob("*.json"))


def test_plan_check_and_later_compare(project):
    goal = "Drafts with tiếng Việt $(touch bad)\nNo network."
    result = invoke("plan", "-", "--check", data=goal)
    args, prompt, cwd = call("claude")
    assert Path(cwd).samefile(project)
    assert "xhigh" in args and "claude-fable-5-2" in args and goal in prompt
    assert not Path("bad").exists()
    saved, = h3.plans_dir().glob("*.md")
    assert saved.read_text().endswith("# Draft\nModule A\n")
    assert saved.stat().st_mode & 0o077 == 0
    assert "Codex finding" in result.stdout and "Gemini finding" in result.stdout
    assert call("codex")[1] == call("agy")[1] and "Module A" in call("agy")[1]
    assert call("codex")[2] != cwd and call("agy")[2] != cwd
    Path("a.txt").write_text("after\n")
    invoke("review", "--against", "plan", "--by", "codex")
    assert "Module A" in call("codex")[1] and "+after" in call("codex")[1]
    assert "No network." in call("codex")[1]
    assert "+after" not in call("agy")[1]


def test_staged_and_context(project):
    Path("a.txt").write_text("staged\n")
    subprocess.run(["git", "add", "a.txt"], check=True)
    Path("a.txt").write_text("later\n")
    invoke("review", "--staged", "--by", "agy")
    assert "+staged" in call("agy")[1] and "+later" not in call("agy")[1]
    assert not Path("codex.json").exists()
    Path("pr.json").write_text(json.dumps({"diff": "PR patch", "test_files": {"x": "test detail"}}))
    invoke("review", "--context-file", "pr.json", "--by", "claude")
    args, prompt, _ = call("claude")
    assert args[args.index("--tools") + 1] == ""
    assert "PR patch" in prompt and "test detail" in prompt and "+later" not in prompt


def test_first_commit(project):
    invoke("review", "--commit", "--by", "codex")
    assert "+before" in call("codex")[1]


def test_partial_and_retry(project):
    Path("agy.fail").touch()
    result = invoke("plan", "build", "--check", ok=False)
    assert "Review incomplete" in result.stderr and "private details" not in result.stderr
    assert "Codex finding" in result.stdout
    Path("agy.fail").unlink()
    Path("claude.fail").touch()
    invoke("review", "plan", "--by", "agy")
    assert "Module A" in call("agy")[1]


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
    for args in (["plan", "--check", "--by", "claude", "-"], ["review"],
                 ["review", "--staged", "--commit"], ["review", "missing.md"],
                 ["review", "plan", "--staged"], ["review", "unknown"]):
        invoke(*args, ok=False)
    Path("large.md").write_text("x" * h3.MAX_CHARS)
    invoke("review", "large.md", ok=False)
    assert not list(project.glob("*.json"))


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
    with pytest.raises(clients.Unavailable):
        clients.complete(provider, "must never be sent", {provider: "test"})


@pytest.mark.parametrize("provider,output", [
    ("claude", '{"subtype":"success","modelUsage":{"other":{}},"result":"different model"}'),
    ("codex", "  "),
    ("agy", '{"event":"result","result":{"status":"ERROR","response":"partial"}}'),
    ("agy", '{"event":"progress"}'),
])
def test_reject_bad_completions(monkeypatch, provider, output):
    monkeypatch.setattr(clients, "check", lambda *args: None)
    monkeypatch.setattr(clients, "run", lambda *args: subprocess.CompletedProcess([], 0, output, ""))
    with pytest.raises(clients.Unavailable):
        clients.complete(provider, "test", {provider: "test", "effort": "xhigh"})
