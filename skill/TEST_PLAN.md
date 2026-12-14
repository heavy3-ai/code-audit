# Heavy3 Code Audit - Test Plans

## Subscription checks

Run the offline suite with `python3 -m pytest skill/scripts/tests` from the repository
root. The subscription tests use stub executables and a temporary Git repository.
Run `/h3 doctor` to check real logins without sending a prompt.

For an opt-in live test with a disposable project and no secrets, check credit settings
first. The following steps consume quota.

1. `/h3 plan Add a CSV export --check` should save a private Markdown plan with the goal
   and produce a second full-council verdict. Check that the project remains unchanged.
2. Make a small tracked edit that omits a requirement. `/h3 review --against plan`
   should compare it with the original request, using all three reviewers.
3. `/h3 review plan` should recheck the saved plan without another planning call.

## Fallback checks without charges

Run `python3 -m pytest skill/scripts/tests/test_subscriptions.py -q`. Check the stubbed routes for a missing CLI or account, a denied model, a missing key, exhausted quota and failed synthesis. A missing Claude login uses two paid requests per successful round with a configured key. The tests use simulated requests. Do not deliberately sign out of a personal account or spend real credits to test fallback.

## Legacy OpenRouter manual checks

These checks use an OpenRouter key and `requests`. Use a disposable project and check the cost prompt before continuing. The default subscription workflow uses different routing and has no separate API cost prompt.

### 1. Environment & Config (5 min)

| ID | Test | Command | Expected | ☐ |
|----|------|---------|----------|---|
| E1 | API key via env | `test -n "$OPENROUTER_API_KEY"` | Exit code 0 | ☐ |
| E2 | API key via .env | `test -s ~/.claude/skills/h3/.env` | File exists and is nonempty | ☐ |
| E3 | Config valid | `python -m json.tool < ~/.claude/skills/h3/config.json` | Valid JSON | ☐ |
| E4 | Config structure | Check config.json | Has subscriptions, model, enable_web_search | ☐ |
| E5 | Scripts readable | `ls -la ~/.claude/skills/h3/scripts/*.py` | Read permissions | ☐ |

### 2. Smart Detection (10 min)

| ID | Test | Command | Expected | ☐ |
|----|------|---------|----------|---|
| S1 | Changes detected | `/h3 --openrouter` (with changes) | Confirms: "Review all changes?" | ☐ |
| S2 | Staged only detected | `/h3 --openrouter` (only staged) | Confirms: "Review staged changes?" | ☐ |
| S3 | Plan detected (cwd) | `/h3 --openrouter` (plan.md exists) | Confirms: "Review this plan?" | ☐ |
| S4 | Plan detected (plans folder) | `/h3 --openrouter` (file in ~/.claude/plans/) | Confirms plan found | ☐ |
| S5 | No changes, no plan | `/h3 --openrouter` (clean repo) | Asks: commit/range/cancel | ☐ |
| S6 | User selects latest commit | Answer "1" to S5 | Reviews HEAD~1..HEAD | ☐ |
| S7 | User specifies range | Answer "2" then "HEAD~5..HEAD" | Reviews specified range | ☐ |

### 3. Explicit Targets - No Confirmation (8 min)

| ID | Test | Command | Expected | ☐ |
|----|------|---------|----------|---|
| X1 | PR number | `/h3 --openrouter pr 123` | Executes directly | ☐ |
| X2 | Plan file | `/h3 --openrouter plan.md` | Executes directly | ☐ |
| X3 | Any .md file | `/h3 --openrouter myplan.md` | Treats as plan, executes directly | ☐ |
| X4 | Commit range | `/h3 --openrouter HEAD~3..HEAD` | Shows summary, executes directly | ☐ |
| X5 | Staged flag | `/h3 --openrouter --staged` | Executes directly | ☐ |
| X6 | Commit flag | `/h3 --openrouter --commit` | Executes directly | ☐ |

### 4. Commit Range Support (5 min)

| ID | Test | Command | Expected | ☐ |
|----|------|---------|----------|---|
| R1 | Last N commits | `/h3 --openrouter HEAD~3..HEAD` | Reviews 3 commits | ☐ |
| R2 | Specific range | `/h3 --openrouter abc123..def456` | Reviews between commits | ☐ |
| R3 | To HEAD | `/h3 --openrouter abc123..HEAD` | Reviews from commit to HEAD | ☐ |
| R4 | Invalid range | `/h3 --openrouter invalid..range` | "Invalid commit range" error | ☐ |
| R5 | Range summary | `/h3 --openrouter HEAD~3..HEAD` | Shows commit table before review | ☐ |

### 5. Scope Modifiers (5 min)

| ID | Test | Command | Expected | ☐ |
|----|------|---------|----------|---|
| L1 | Staged only | `/h3 --openrouter --staged` | Only git diff --cached | ☐ |
| L2 | Last commit | `/h3 --openrouter --commit` | Reviews HEAD~1..HEAD | ☐ |
| L3 | Free model | `/h3 --free` | Uses free model | ☐ |
| L4 | No staged changes | `/h3 --openrouter --staged` (nothing staged) | "No staged changes" error | ☐ |
| L5 | Streaming | `/h3 --openrouter` | Text appears incrementally | ☐ |

### 6. Plan & PR Review (5 min)

| ID | Test | Command | Expected | ☐ |
|----|------|---------|----------|---|
| P1 | Plan with path | `/h3 --openrouter plan path/to/plan.md` | Reviews specified file | ☐ |
| P2 | Plan shorthand | `/h3 --openrouter myplan.md` | Reviews as plan | ☐ |
| P3 | PR valid | `/h3 --openrouter pr <real-pr-number>` | Fetches & reviews PR | ☐ |
| P4 | PR invalid | `/h3 --openrouter pr 99999` | Error message | ☐ |

### 7. Model Override (5 min)

| ID | Test | Command | Expected Model | ☐ |
|----|------|---------|----------------|---|
| M1 | Shortcut: glm | `/h3 --model glm` | z-ai/glm-5 | ☐ |
| M1b | Shortcut: kimi | `/h3 --model kimi` | moonshotai/kimi-k2.5 | ☐ |
| M2 | Shortcut: gpt | `/h3 --model gpt` | openai/gpt-6.2-sol | ☐ |
| M3 | Shortcut: deepseek | `/h3 --model deepseek` | deepseek/deepseek-v4-pro | ☐ |
| M4 | Shortcut: free | `/h3 --model free` | Config free_model | ☐ |
| M5 | Full slug | `/h3 --model anthropic/claude-3-haiku` | Exact model | ☐ |

### 8. Council Mode (10 min)

| ID | Test | Command | Expected | ☐ |
|----|------|---------|----------|---|
| C1 | Council code | `/h3 --openrouter --council` | 3 models in parallel | ☐ |
| C2 | Council plan | `/h3 --openrouter plan.md --council` | Architecture review | ☐ |
| C3 | Council PR | `/h3 --openrouter pr <num> --council` | PR with 3 models | ☐ |
| C4 | Council range | `/h3 --openrouter HEAD~3..HEAD --council` | Range with 3 models | ☐ |
| C5 | Progress display | `/h3 --openrouter --council` | "[1/3] ✓ Correctness Expert" | ☐ |
| C6 | Council order | Check output | Correctness → Performance → Security | ☐ |
| C7 | 3-column table | Check output | Comparison table shown | ☐ |

### 9. Error Handling (5 min)

| ID | Test | Scenario | Expected | ☐ |
|----|------|----------|----------|---|
| E1 | No API key | Unset key, no .env | Clear error with instructions | ☐ |
| E2 | Invalid API key | Set wrong key | "Invalid API key" | ☐ |
| E3 | Retry on timeout | Slow response | Retries with backoff (2s,4s,8s) | ☐ |
| E4 | Empty response | API returns empty | "Empty content" error | ☐ |
| E5 | Invalid commit range | `/h3 --openrouter bad..range` | "Invalid commit range" | ☐ |

### 10. Context Handling (5 min)

| ID | Test | Scenario | Expected | ☐ |
|----|------|----------|----------|---|
| X1 | Small diff | <10K tokens | Full context sent | ☐ |
| X2 | Truncation | Large diff | Shows [... truncated ...] | ☐ |
| X3 | Large change | >50 files | Module selection UI | ☐ |

## Sign-Off

| Tester | Date | Pass/Fail | Notes |
|--------|------|-----------|-------|
| | | | /58 |
