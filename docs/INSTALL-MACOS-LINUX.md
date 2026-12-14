# Install on macOS or Linux

You need Git and Python 3.9+. The default planner and reviewer use the Python standard library, including for paid fallback.

## Install once

```bash
git clone https://github.com/heavy3-ai/code-audit.git
cd code-audit
python3 --version
mkdir -p ~/.claude/skills
test -e ~/.claude/skills/h3 || ln -s "$PWD/skill" ~/.claude/skills/h3
```

If `~/.claude/skills/h3` already exists, check it with `ls -ld ~/.claude/skills/h3` before linking. For an existing link, [update the clone](#update) instead. For terminal-only use, skip the link and use the full path to `skill/scripts/h3.py`.

## Sign in and check the routes

Install the native CLIs you want to use and sign in to each account. Skip any you have already signed in to.

```bash
claude auth login
codex login
agy login
python3 ~/.claude/skills/h3/scripts/h3.py doctor
```

Use your Claude, ChatGPT and Google accounts respectively. `doctor` sends no council prompts. Check the reported routes and [account limits](../README.md#accounts-and-limits). All three members are required. If any access is missing, either restore it or [enable paid OpenRouter fallback](CONFIGURATION.md#paid-fallback). An existing key enables automatic charges without another prompt. Keep the key out of the environment and `skill/.env` to prevent this.

## Try it in your project

Open Claude Code in the project you want to work on. Run each line separately. Planning and review consume usage.

```text
/h3 doctor
/h3 plan Add CSV export without changing the filters
/h3 review plan
```

Give the assignments to your coding agents. After implementation, run `/h3 review --against plan`. For terminal examples and the optional API-only workflow, see the [command guide](../README.md#quick-start) and [legacy setup](CONFIGURATION.md#legacy-openrouter-reviews).

## Update

From the original `code-audit` clone, run `git pull --ff-only`. The link follows the updated files. Restart Claude Code and run `/h3 doctor` before your next plan or review.

## Uninstall

Confirm `~/.claude/skills/h3` is a symlink with `ls -ld`, then run `unlink ~/.claude/skills/h3`. The clone, its private configuration and [saved plans](CONFIGURATION.md#plans-and-review-inputs) remain on disk.
