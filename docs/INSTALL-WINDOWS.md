# Install - Windows

## 1. Clone and Link

**PowerShell (Run as Administrator):**

```powershell
git clone https://github.com/heavy3-ai/code-audit.git
cd code-audit
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.claude\skills"
New-Item -ItemType SymbolicLink -Path "$env:USERPROFILE\.claude\skills\h3" -Target "$(Get-Location)\skill" -Force
```

**Can't run as admin?** Use copy instead:

```powershell
Copy-Item -Recurse -Force skill "$env:USERPROFILE\.claude\skills\h3"
```

## 2. Check your subscriptions

With Python 3.9+ installed, sign in using Claude Code, Codex and Antigravity CLI
where available. A missing CLI or login uses paid OpenRouter fallback for that seat
when a key is configured. Both planning and review require all three members. Run `/h3 doctor` in Claude Code. You can now use
`/h3 plan <goal>`, `/h3 review plan` and `/h3 review`. Check
[account limits](../README.md#accounts-and-limits) before use.

## Optional dependency for legacy OpenRouter reviews

```powershell
pip install requests
```

## Optional OpenRouter API key

Get a free key at [openrouter.ai/keys](https://openrouter.ai/keys)

```powershell
"OPENROUTER_API_KEY=sk-or-xxx" | Out-File -Encoding utf8 "$env:USERPROFILE\.claude\skills\h3\.env"
```

## Examples

```bash
/h3 --openrouter # Single OpenRouter review
/h3 --openrouter --council  # Legacy OpenRouter council
/h3 pr 123       # Review PR
```

## Update

**Symlink:** `cd code-audit && git pull`

**Copy:** Re-run the copy command after `git pull`

## Troubleshooting

**Python not found?** Reinstall Python and check "Add Python to PATH"

**Symlink failed?** Run PowerShell as Administrator, or use the copy method
