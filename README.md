# Human PR Reviewer Skill for Claude Code

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Claude Code](https://img.shields.io/badge/Claude-Code-5A67D8)](https://claude.ai/code)

A more human take on PR review automation. Drafts the review for you, but
refuses to post anything under your name until you've put your own words
into it.

## Attribution

This skill is a personal fork of
[`SpillwaveSolutions/pr-reviewer-skill`](https://github.com/SpillwaveSolutions/pr-reviewer-skill),
with the communication-focused patterns from
[`code-review-excellence`](https://github.com/wshobson/agents/blob/main/plugins/developer-essentials/skills/code-review-excellence/SKILL.md)
folded in.

**My personal take**: PR review should have a human touch. If a person is
named as the reviewer, they should actually look at the code. Otherwise it's
just agents reviewing agents in an ouroboros, and at that point why is a
person assigned at all? So posting is gated: you can't post a review under
your name until you've edited the draft or written your own notes for it.

## Overview

This is a Claude Code skill that does the boring half of code review for you
- fetching the PR diff, comments, commits and linked issues, and scaffolding
the review files - while keeping the judgement step in human hands. Every
action after drafting goes through one script, `scripts/review.py`, which
refuses to post until a human has touched the text.

There are no slash commands. You say "open it", "approve", "request changes"
or "just comment" in plain words, and the agent runs the matching
`review.py` command. You can also run it yourself in a terminal. This works
the same in Claude Code, Codex, Cursor, Gemini CLI, or with no agent at all.

## Features

- **Automated Data Collection** - Fetches PR metadata, diffs, comments, commits, and related issues via GitHub CLI
- **Systematic Analysis** - Reviews against comprehensive criteria: security, testing, maintainability, performance
- **Structured Review Files** - Generates detailed internal review, clean public review, and inline comment templates
- **Human-Touch Gate** - `approve`, `request-changes` and `comment` refuse to post until you've edited the draft or written your own notes. No more drive-by approvals.
- **Write It Your Way** - edit the AI draft, write rough bullets in `pr/notes.md` and have the agent expand them, or skip the AI draft and write from a blank skeleton
- **Works in Any Harness** - plain-language actions backed by a normal script, not harness-specific slash commands
- **Communication Patterns Built In** - Severity tags (`[blocking]`, `[important]`, `[nit]`, `[suggestion]`, `[learning]`, `[question]`, `[praise]`), question approach, and suggest-don't-command phrasing baked into the templates
- **Inline Comments** - Adds specific feedback directly to code lines with posting commands
- **Ticket Tracking** - Extracts and links JIRA/GitHub issue references
- **Professional Templates** - Clean, respectful review format without emojis or excessive formatting

## Installation

### Claude Code Plugin Marketplace

Use this path for Claude Code. The repo should be registered as a Claude Code
plugin marketplace, then installed with the namespaced `plugin@marketplace`
syntax:

```bash
# In Claude Code
/plugin marketplace add petems/human-pr-review-skill

# Install the plugin from that marketplace
/plugin install human-pr-reviewer@petems-human-pr-review
```

The repository includes the marketplace and plugin metadata files required by
Claude Code:

```text
├── .claude-plugin/
│   ├── marketplace.json
│   └── plugin.json
├── SKILL.md
├── references/
├── scripts/
└── README.md
```

Minimal marketplace shape:

```json
{
  "$schema": "https://json.schemastore.org/claude-code-marketplace.json",
  "name": "petems-human-pr-review",
  "version": "1.0.0",
  "description": "Human-in-the-loop PR review skill for Claude Code",
  "owner": {
    "name": "Peter Souter"
  },
  "plugins": [
    {
      "name": "human-pr-reviewer",
      "description": "Drafts GitHub PR reviews and refuses to post until a human has edited them.",
      "version": "3.0.0",
      "source": ".",
      "category": "productivity"
    }
  ]
}
```

Use `.claude-plugin` with a hyphen. Do not use `.claude_plugin`.

### Other Agents with `npx skills add`

Use this path for Codex, Cursor, and other agents that support Agent Skills:

```bash
npx skills add petems/human-pr-review-skill
```

You can also install from the GitHub URL:

```bash
npx skills add https://github.com/petems/human-pr-review-skill
```

This keeps the skill install agent-agnostic: the installer finds the skill,
places it in the right location for the selected agent, and preserves the
bundled `references/` and `scripts/` resources.

### Requirements

1. **Install GitHub CLI** (if not already installed):
   ```bash
   # macOS
   brew install gh

   # Linux
   sudo apt install gh  # or yum, dnf, etc.

   # Windows
   winget install GitHub.cli
   ```

2. **Authenticate with GitHub**:
   ```bash
   gh auth login
   ```

3. **Install Python dependencies** (if needed):
   ```bash
   pip install requests  # Only needed for add_inline_comment.py
   ```

### Packaging Notes

Keep install metadata separate from skill instructions:

- `.claude-plugin/marketplace.json` belongs at the marketplace root.
- `.claude-plugin/plugin.json` belongs at the plugin root.
- `SKILL.md` is the skill entrypoint for this single-skill repository.
- `references/` is for detailed material the agent should read only when
  needed, such as review criteria, scenarios, and troubleshooting.
- `scripts/` is for deterministic helper code that the skill can run without
  re-generating it.
- Keep `SKILL.md` focused on the workflow and link to `references/` for longer
  supporting material.

## Quick Start

### Basic PR Review

1. **Fetch PR data**:
   ```bash
   python scripts/fetch_pr_data.py https://github.com/owner/repo/pull/123
   ```

2. **Analyze the PR** by reading the generated files:
   ```
   /tmp/PRs/<repo-name>/123/SUMMARY.txt
   /tmp/PRs/<repo-name>/123/diff.patch
   /tmp/PRs/<repo-name>/123/metadata.json
   ```

3. **Generate review files** with your findings:
   ```bash
   python scripts/generate_review_files.py /tmp/PRs/<repo-name>/123 --findings findings.json
   ```

4. **Open the review**:
   ```bash
   python scripts/review.py open /tmp/PRs/<repo-name>/123
   ```
   Then write it, one of three ways:
   - **Edit `pr/human.md`** - that's what gets posted under your name.
   - **Write bullets in `pr/notes.md`** and tell the agent "draft from my
     notes". It expands them into `pr/human.md`, keeping your points and
     adding nothing else. Tag a bullet `[expand]` to let it fill in detail
     from its own analysis.
   - **Write from scratch** - run step 3 without `--findings` and you get a
     blank skeleton instead of an AI draft.

5. **Post** (refuses unless step 4 changed something):
   ```bash
   python scripts/review.py approve         /tmp/PRs/<repo-name>/123
   python scripts/review.py request-changes /tmp/PRs/<repo-name>/123
   python scripts/review.py comment         /tmp/PRs/<repo-name>/123
   ```
   Add `--dry-run` to see the `gh` command without posting. Add `--as-is` to
   deliberately post the AI draft unedited.

### Saying it to your agent

You don't need to remember the commands. In any agent:

| Say | Runs |
|---|---|
| "open it" | `review.py open` |
| "draft from my notes" | agent writes `human.md` from `notes.md`, then `review.py record-draft` |
| "is it ready?" | `review.py status` |
| "approve" / "LGTM" | `review.py approve` |
| "request changes" / "needs changes" | `review.py request-changes` |
| "just comment" | `review.py comment` |

The agent always asks which verdict you want if you only say "post it".

### How the gate works

`generate_review_files.py` stores a hash of the AI draft in
`.review_state.json`. Posting is allowed only if:

- `pr/human.md` differs from the last AI-written version, **or**
- `pr/human.md` was drafted from your `pr/notes.md` and the notes haven't
  changed since, **or**
- you pass `--as-is`.

It also refuses while `TODO(human)` placeholders remain, and won't post the
same text twice without `--repost`. This guards against accidents, not
against someone set on bypassing it.

## Workflow

```
┌─────────────────────────────────────────────────────────────────┐
│ 1. Fetch PR Data                                                │
│    python scripts/fetch_pr_data.py <pr_url>                     │
│    → Collects metadata, diff, comments, commits, issues         │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 2. Analyze PR                                                   │
│    → Read SUMMARY.txt, diff.patch, metadata.json                │
│    → Apply review criteria (security, testing, etc.)            │
│    → Create findings JSON with your analysis                    │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 3. Generate Review Files                                        │
│    python scripts/generate_review_files.py <dir> --findings ... │
│    → human.md (AI draft), notes.md (yours), review.md, inline.md│
│    → .review_state.json records the draft's hash                │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 4. MANDATORY: You write it                                      │
│    review.py open → files open in your editor                   │
│    → Edit human.md, or write notes.md + "draft from my notes"   │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│ 5. Post (gated on step 4)                                       │
│    review.py approve | request-changes | comment                │
│    → Refuses if human.md is still the untouched AI draft        │
│    → One gh pr review call with human.md as the body            │
│    → Optionally post inline comments from pr/inline.md          │
└─────────────────────────────────────────────────────────────────┘
```

## Review Criteria

This skill reviews PRs against comprehensive industry-standard criteria:

### 1. Functionality & Correctness
- Does code solve the intended problem?
- Are there bugs or logical errors?
- Edge cases and error handling covered?

### 2. Security & Best Practices
- Common vulnerabilities (SQL injection, XSS, CSRF)?
- Secrets not hardcoded?
- Dependencies justified and secure?

### 3. Testing & Quality Assurance
- Tests exist for new code?
- Tests cover happy paths, errors, edge cases?
- CI/CD checks pass?

### 4. Readability & Maintainability
- Code clarity and meaningful names?
- Functions follow Single Responsibility?
- Code duplication avoided (DRY)?

### 5. Performance & Efficiency
- Algorithm efficiency (avoid O(n²) where possible)?
- Scalability under load?

### 6. Style & Conventions
- Follows project linter rules?
- Consistent with existing codebase?

### 7. Overall PR Quality
- PR scope focused (single feature/fix)?
- Clean commit history?
- Clear PR description?

**See `references/review_criteria.md` for complete checklist.**

## Scripts

### `fetch_pr_data.py`

Automated PR data collection and organization.

```bash
python scripts/fetch_pr_data.py <pr_url> [options]

Options:
  --output-dir DIR    Base output directory (default: /tmp)
  --no-clone         Skip cloning repository (faster)
```

**Output structure**:
```
/tmp/PRs/<repo-name>/<PR-NUMBER>/
├── metadata.json           # PR metadata (title, author, branches, etc.)
├── diff.patch             # PR diff from gh CLI
├── git_diff.patch         # Git diff (if cloned)
├── comments.json          # Review comments on code
├── commits.json           # Commit history
├── related_issues.json    # Linked GitHub issues
├── ticket_numbers.json    # Extracted ticket references
├── SUMMARY.txt            # Human-readable summary
└── source/                # Cloned repository (if not --no-clone)
```

### `generate_review_files.py`

Generates structured review documents from analysis findings.

```bash
python scripts/generate_review_files.py <pr_review_dir> [--findings <findings_json>] [--metadata <metadata_json>] [--force]
```

**Creates**:
- `pr/human.md` - Clean review for posting (no emojis, em-dashes, line numbers). AI draft, or a blank skeleton without `--findings`
- `pr/notes.md` - Your notes outline. Created once, never overwritten
- `pr/review.md` - Detailed internal review with emojis and line numbers
- `pr/inline.md` - Proposed inline comments with posting commands
- `.review_state.json` - PR coordinates and draft hash for the gate

Picks up `<pr_review_dir>/metadata.json` automatically. Refuses to overwrite
a `human.md` you've edited unless you pass `--force`.

### `review.py`

Opens, checks, and posts the review. The same commands the agent runs.

```bash
python scripts/review.py open            <dir> [--editor CMD] [--print-only]
python scripts/review.py status          <dir>
python scripts/review.py record-draft    <dir>   # agent runs this after drafting from notes
python scripts/review.py approve         <dir> [--dry-run] [--as-is] [--repost]
python scripts/review.py request-changes <dir> [--dry-run] [--as-is] [--repost]   # alias: needs-changes
python scripts/review.py comment         <dir> [--dry-run] [--as-is] [--repost]
```

`open` uses `$HUMAN_PR_REVIEW_EDITOR`, else the first of `code`, `cursor`,
`zed`, `subl` on your PATH, else prints the file paths. Exit code 2 means the
gate refused.

**Example findings JSON**:
```json
{
  "summary": "Overall assessment of the PR",
  "metadata": {
    "repository": "owner/repo",
    "number": 123,
    "title": "PR title",
    "author": "username"
  },
  "blockers": [
    {
      "category": "Security",
      "issue": "SQL injection vulnerability",
      "file": "src/db/queries.py",
      "line": 45,
      "details": "Using string concatenation for SQL query",
      "fix": "Use parameterized queries",
      "code_snippet": "result = db.execute('SELECT * FROM users WHERE id = ' + user_id)"
    }
  ],
  "important": [...],
  "nits": [...],
  "suggestions": ["Consider adding...", "Future enhancement..."],
  "questions": ["Is this intended to...", "Should we..."],
  "praise": ["Excellent test coverage", "Clear documentation"],
  "inline_comments": [
    {
      "file": "src/app.py",
      "line": 42,
      "comment": "Consider edge case handling for empty input",
      "code_snippet": "def process(data):\n    return data.strip()",
      "start_line": 41,
      "end_line": 43
    }
  ]
}
```

### `add_inline_comment.py`

Posts inline comments to specific lines in a PR.

```bash
python scripts/add_inline_comment.py <owner> <repo> <pr_number> <commit_id> <file_path> <line> "<comment>" [options]

Options:
  --side RIGHT|LEFT       Side of diff (default: RIGHT)
  --start-line N         Starting line for multi-line comment
  --start-side RIGHT|LEFT Starting side for multi-line comment
```

**Example**:
```bash
python scripts/add_inline_comment.py facebook react 28476 latest "packages/react/src/React.js" 42 "Consider edge case handling here"
```

## Usage with Claude Code

When you install this skill, Claude Code can automatically use it when you:

1. Provide a GitHub PR URL and request a review
2. Say "review this PR" or "code review"
3. Ask to check PR quality before merging
4. Mention GitHub PR review in any context

**Trigger phrases**:
- "review pr"
- "human pr review"
- "human review"
- "code review"
- "review pull request"
- "check pr"
- "github.com/*/pull/*" (any PR URL)

## Examples

### Example 1: Quick Review

```
User: Can you review this PR? https://github.com/facebook/react/pull/28476

Claude Code:
1. Runs fetch_pr_data.py to collect all PR data
2. Reads SUMMARY.txt and metadata.json for context
3. Scans diff.patch for critical issues
4. Applies security, functionality, and testing criteria
5. Creates findings JSON with analysis
6. Runs generate_review_files.py to create review files
7. Runs review.py open so you can edit pr/human.md or write pr/notes.md
8. Waits for you to say approve, request changes, or comment
```

### Example 2: Comprehensive Review with Inline Comments

```
User: Do a thorough review and add inline comments where needed

Claude Code:
1. Fetches complete PR data including cloned repository
2. Analyzes all files against full review_criteria.md checklist
3. Identifies blockers, important issues, and nits
4. Creates findings JSON with detailed inline_comments array
5. Generates all review files (review.md, human.md, inline.md)
6. Opens the files for you with review.py open
7. You edit or write notes, pick a verdict, and optionally post inline comments
```

### Example 3: Security-Focused Review

```
User: Check this PR for security issues

Claude Code:
1. Fetches PR data
2. Focuses on security criteria (SQL injection, XSS, secrets, etc.)
3. Examines dependencies and authentication changes
4. Reports security findings with severity levels
5. Generates review with security-focused recommendations
```

## Best Practices

### Communication
- **Be constructive** - Frame as suggestions, not criticism
- **Explain why** - Don't just say what's wrong, explain why it matters
- **Acknowledge good work** - Call out excellent practices
- **Prioritize** - Focus on blockers first, style issues last

### Review Efficiency
- **Use scripts** - Automate data fetching and comment posting
- **Reference criteria** - Use `review_criteria.md` as checklist
- **Focus review** - Critical issues > Important > Nice-to-have
- **Be timely** - Review promptly (within 24 hours if possible)

### Inline Comments
- **Be specific** - Reference exact lines and files
- **Provide examples** - Show better alternatives
- **Test first** - Try inline comments on test PRs
- **Use sparingly** - Too many inline comments can overwhelm

## Troubleshooting

### "gh CLI not found"
Install GitHub CLI: https://cli.github.com/

### "Permission denied" errors
Check authentication:
```bash
gh auth status
gh auth refresh -s repo
```

### "Invalid PR URL"
Ensure URL format: `https://github.com/owner/repo/pull/NUMBER`

### Rate limit errors
```bash
# Check rate limit
gh api /rate_limit

# Authenticated users get higher limits
gh auth login
```

## Reference Documentation

- **`references/human_review_principles.md`** - How to phrase feedback (severity tags, question approach, sandwich method, handling disagreements)
- **`references/review_criteria.md`** - What to look for: complete checklist with examples
- **`references/gh_cli_guide.md`** - GitHub CLI commands and patterns
- **`references/scenarios.md`** - Common review workflows
- **`references/troubleshooting.md`** - Common issues and fixes
- **`SKILL.md`** - Detailed skill documentation for Claude Code

## Resources

- [GitHub PR Review Documentation](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/reviewing-changes-in-pull-requests)
- [Google Engineering Practices](https://google.github.io/eng-practices/review/)
- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [GitHub CLI Documentation](https://cli.github.com/manual/)

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- Forked from [SpillwaveSolutions/pr-reviewer-skill](https://github.com/SpillwaveSolutions/pr-reviewer-skill)
- Communication patterns adapted from [`code-review-excellence`](https://github.com/wshobson/agents/blob/main/plugins/developer-essentials/skills/code-review-excellence/SKILL.md)
- Built for [Claude Code](https://claude.ai/code)
- Uses [GitHub CLI](https://cli.github.com/) for API interactions

## Support

For issues, questions, or suggestions:
- Consult `SKILL.md` and the `references/` directory
- Upstream issues belong in the original [pr-reviewer-skill repo](https://github.com/SpillwaveSolutions/pr-reviewer-skill/issues)

---

**Made with care for better code reviews - by humans, for humans**
