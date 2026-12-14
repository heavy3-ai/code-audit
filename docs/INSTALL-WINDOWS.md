# Install on Windows

Use PowerShell with Git and Python 3.9+. The default planner and reviewer use the Python standard library, including for paid fallback. If your Python installation has no `py` launcher, use `python` in place of `py -3`.

## Install once

```powershell
git clone https://github.com/heavy3-ai/code-audit.git
Set-Location code-audit
py -3 --version
$skill = "$env:USERPROFILE\.claude\skills\h3"
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.claude\skills"
New-Item -ItemType SymbolicLink -Path $skill -Target (Resolve-Path .\skill).Path
```

If the destination exists, inspect it before installing again. If symlinks are unavailable and the destination is absent, copy the skill with `Copy-Item -Recurse .\skill -Destination $skill`. For terminal-only use, skip the link and use the full path to `skill\scripts\h3.py`.

## Sign in and check the routes

Install the native CLIs you want to use and sign in to each account. Skip any you have already signed in to.

```powershell
claude auth login
codex login
agy login
py -3 "$env:USERPROFILE\.claude\skills\h3\scripts\h3.py" doctor
```

Use your Claude, ChatGPT and Google accounts respectively. `doctor` sends no council prompts. Check the reported routes and [account limits](../README.md#accounts-and-limits). All three members are required. Restore missing access or [enable paid OpenRouter fallback](CONFIGURATION.md#paid-fallback). An existing key enables automatic charges without another prompt. To prevent this, keep it out of both the environment and `%USERPROFILE%\.claude\skills\h3\.env`.

## Try it in your project

Open Claude Code in your target project and run each line separately. Planning and review consume usage.

```text
/h3 doctor
/h3 plan Add CSV export without changing the filters
/h3 review plan
```

Give the assignments to your coding agents. After implementation, run `/h3 review --against plan`. From a terminal, replace `doctor` in the PowerShell command with `plan "your goal"` or `review --against plan`. See [legacy setup](CONFIGURATION.md#legacy-openrouter-reviews) for optional API-only reviews.

## Update

Run `git pull --ff-only` from the original clone. A symlink picks up the changes automatically. For a copied install, preserve your local configuration and refresh the installed files from `skill`. Restart Claude Code and run `/h3 doctor` before your next plan or review.
