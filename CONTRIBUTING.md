# Contributing to Heavy3 Code Audit

Thank you for your interest in contributing!

## How to Contribute

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Test locally by installing the skill
5. Commit your changes (`git commit -m 'Add amazing feature'`)
6. Push to the branch (`git push origin feature/amazing-feature`)
7. Open a Pull Request

## Development Setup

```bash
# Clone your fork
git clone https://github.com/YOUR_USERNAME/code-audit.git
cd code-audit

# Run the offline suite in a virtual environment
python3 -m venv venv
source venv/bin/activate
python3 -m pip install -r skill/requirements-dev.txt
python3 -m pytest skill/scripts/tests -q
```

No account or API key is needed for the offline suite. For live testing see the [installation guide](README.md#quick-start) and [manual checks](skill/TEST_PLAN.md). Run `/h3 doctor` first. An existing key can enable paid fallback without confirmation.

## Guidelines

- Keep changes focused and minimal
- Test on both macOS/Linux and Windows if possible
- Update documentation for any new features
- Follow existing code style
- Ensure all scripts work cross-platform

## Project Structure

```
code-audit/
├── skill/
│   ├── SKILL.md          # Skill manifest (YAML frontmatter + instructions)
│   ├── config.json       # User configuration
│   ├── TEST_PLAN.md      # Manual integration test plan
│   └── scripts/
│       ├── h3.py         # Full council, plans and reviews
│       ├── subscriptions.py  # CLI logins and model calls
│       ├── fallback.py   # Automatic per-member OpenRouter fallback
│       ├── review.py     # Legacy single and free reviews
│       ├── council.py    # Legacy API council
│       ├── list-free-models.py  # Free model discovery
│       └── tests/        # pytest suite
├── docs/                 # Install, configuration, methodology, troubleshooting
├── examples/             # Example configurations
└── README.md
```

## Ideas for Contributions

- Improved error messages and diagnostics
- Additional review type templates
- Better context gathering heuristics
- Performance optimizations
- Documentation improvements
