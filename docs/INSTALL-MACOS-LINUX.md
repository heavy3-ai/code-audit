# Install - macOS / Linux

## 1. Clone and Link

```bash
git clone https://github.com/heavy3-ai/code-audit.git
cd code-audit
mkdir -p ~/.claude/skills
ln -sf "$(pwd)/skill" ~/.claude/skills/h3
```

## 2. Check your subscriptions

With Python 3.9+ installed, sign in using Claude Code, Codex and Antigravity CLI
where available. A missing CLI or login uses paid OpenRouter fallback for that seat
when a key is configured. Both planning and review require all three members. Run `/h3 doctor` in Claude Code. You can now use
`/h3 plan <goal>`, `/h3 review plan` and `/h3 review`. Check
[account limits](../README.md#accounts-and-limits) before use.

## Optional dependency for legacy OpenRouter reviews

```bash
pip install requests
```

## Optional OpenRouter API key

Get a free key at [openrouter.ai/keys](https://openrouter.ai/keys)

```bash
echo 'OPENROUTER_API_KEY=sk-or-xxx' > ~/.claude/skills/h3/.env
```

## Examples

```bash
/h3 --openrouter # Single OpenRouter review
/h3 --openrouter --council  # Legacy OpenRouter council
/h3 pr 123       # Review PR
```

## Update

```bash
cd /path/to/code-audit && git pull
```

## Uninstall

```bash
rm ~/.claude/skills/h3
```
