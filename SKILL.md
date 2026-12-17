---
name: human-pr-reviewer
description: >
  Human-focused GitHub Pull Request code review skill. Use when asked to
  "review this PR", "human pr review", "code review", "review pull request",
  "check this PR", or when a GitHub PR URL is provided. Fetches PR metadata,
  diff, comments, commits, and related issues using gh CLI, drafts a review
  workspace, and refuses to post anything under your name until a human has
  edited the review or written their own notes for it.
version: 3.0.0
category: code-review
triggers:
  - review pr
  - human pr review
  - human review
  - code review
  - review pull request
  - check pr
  - pr review
  - github.com/*/pull/*
author: Peter Souter
license: MIT
tags:
  - github
  - code-review
  - pull-request
  - quality-assurance
  - human-in-the-loop
---

# Human PR Reviewer Skill

A more human take on PR review automation. Drafts the review for you, but
refuses to post anything until you've actually opened it in your IDE and
looked at it.

## Attribution

This skill is a personal fork of
[`SpillwaveSolutions/pr-reviewer-skill`](https://github.com/SpillwaveSolutions/pr-reviewer-skill),
with the communication-focused patterns from
[`code-review-excellence`](https://github.com/wshobson/agents/blob/main/plugins/developer-essentials/skills/code-review-excellence/SKILL.md)
folded in.

**My personal take**: PR review should have a human touch. If a person is
named as the reviewer, they should actually look at the code. Otherwise it's
just agents reviewing agents in an ouroboros, and at that point why is a
person assigned at all? So the post step refuses to run until you've put
your own words into the review - either by editing the draft, or by writing
your own notes for the agent to expand.

## What this skill does

Conduct PR reviews on GitHub by automating the boring parts (data collection,
file scaffolding, posting commands) and leaving the judgement to a human:

## Table of Contents

- [Purpose](#purpose)
- [When to Use](#when-to-use)
- [Review Process Workflow](#review-process-workflow)
- [Reference Documentation](#reference-documentation)
- [Scripts Reference](#scripts-reference)
- [Best Practices](#best-practices)
- [Quick Reference Commands](#quick-reference-commands)
- [Tips for Effective Reviews](#tips-for-effective-reviews)
- [Resources](#resources)

## Purpose

This skill performs code reviews by:

1. **Automating data collection** - Fetching all PR-related information (metadata, diff, comments, commits, issues)
2. **Organizing review workspace** - Creating structured directory with all artifacts
3. **Applying systematic criteria** - Reviewing against comprehensive quality checklist
4. **Facilitating inline feedback** - Optionally adding comments directly to PR code
5. **Ensuring completeness** - Checking functionality, security, testing, maintainability

## When to Use

Activate this skill when:
- A GitHub PR URL is provided with a review request
- Receiving "review this PR" or "code review" requests
- Checking PR quality before merging
- Providing systematic feedback on proposed changes
- GitHub PR review is mentioned in any context

## Review Process Workflow

**IMPORTANT**: This skill uses a **gated approval process**. Every review
action goes through `scripts/review.py`, which refuses to post until a human
has touched the text. There are no slash commands: they collide with harness
built-ins and plugin namespaces, and they behave differently in every agent.
Users ask in plain words; you run the matching script command.

### Overview

1. **Fetch PR data** - Collect all information
2. **Generate review files** - Draft `human.md`, plus `review.md`, `inline.md`
   and an empty `notes.md` outline for the reviewer
3. **Open** - `review.py open` puts the files in front of the reviewer
4. **Human writes** - edits `human.md`, or writes `notes.md` bullets and asks
   you to "draft from my notes"
5. **Post** - `review.py approve`, `request-changes`, or `comment`. All three
   refuse unless step 4 happened.

### Action vocabulary

Map what the user says to a `review.py` command. Always pass the review
directory explicitly.

| User says (examples) | Run |
|---|---|
| "open it", "show me", "let me look", `/show` | `python scripts/review.py open <dir>` |
| "status", "is it ready?" | `python scripts/review.py status <dir>` |
| "draft from my notes", "write it up from my notes" | see [Drafting from notes](#drafting-from-notes) |
| "approve", "LGTM", "ship it", `/send` | `python scripts/review.py approve <dir>` |
| "request changes", "needs changes", "needs updates", "decline", `/send-decline` | `python scripts/review.py request-changes <dir>` |
| "just comment", "comment only", "no verdict" | `python scripts/review.py comment <dir>` |

Rules:

- **Never infer the verdict.** If the user says "post it" without saying
  approve / request changes / comment, ask which one.
- **Never pass `--as-is`** unless the user explicitly asks to post the AI
  draft unedited in the current message.
- **Never edit `pr/human.md` or `pr/notes.md` yourself**, except when drafting
  from notes as described below. The gate compares hashes; editing
  `human.md` on your own would fake the human's sign-off.
- If the gate refuses, show the user the script's message verbatim. Do not
  work around it.
- `--dry-run` checks the gate and prints the `gh` command without posting.
  Use it if the user wants to see what would happen.

### Step 1: Fetch PR Data

Use `fetch_pr_data.py` to automatically collect all PR information:

```bash
python scripts/fetch_pr_data.py <pr_url> [--output-dir <dir>] [--no-clone]
```

**Actions performed:**
- Parse PR URL to extract owner, repo, and PR number
- Create directory structure: `<output-dir>/PRs/<repo-name>/<PR-NUMBER>/`
- Fetch PR metadata (title, author, state, branches, labels)
- Download PR diff and commit history
- Retrieve all PR comments and reviews
- Extract ticket references (JIRA, GitHub issues)
- Optionally clone source branch and generate git diff

**Example:**
```bash
python scripts/fetch_pr_data.py https://github.com/facebook/react/pull/28476

# Custom output directory
python scripts/fetch_pr_data.py https://github.com/owner/repo/pull/123 --output-dir /tmp/reviews

# Skip cloning (faster, no git diff)
python scripts/fetch_pr_data.py https://github.com/owner/repo/pull/123 --no-clone
```

**Output structure:**
```
/tmp/PRs/<repo-name>/<PR-NUMBER>/
├── metadata.json           # PR metadata (title, author, branches)
├── diff.patch             # PR diff from gh CLI
├── git_diff.patch         # Git diff (if cloned)
├── comments.json          # Review comments on code
├── commits.json           # Commit history
├── related_issues.json    # Linked GitHub issues
├── ticket_numbers.json    # Extracted ticket references
├── SUMMARY.txt            # Human-readable summary
└── source/                # Cloned repository (if not --no-clone)
```

### Step 2: Analyze PR Data

After fetching, analyze collected data against review criteria:

1. Read `SUMMARY.txt` - High-level overview
2. Review `metadata.json` - PR context, labels, assignees
3. Examine `diff.patch` - Code changes
4. Check `comments.json` - Existing feedback
5. Review `commits.json` - Commit quality and messages
6. Check `related_issues.json` - Linked tickets/issues
7. Apply review criteria - Evaluate against comprehensive checklist

Use the Read tool to examine files:
```
Read /tmp/PRs/<repo-name>/<PR-NUMBER>/SUMMARY.txt
Read /tmp/PRs/<repo-name>/<PR-NUMBER>/metadata.json
Read /tmp/PRs/<repo-name>/<PR-NUMBER>/diff.patch
```

### Step 3: Generate Review Files

**CRITICAL**: After analysis, use `generate_review_files.py` to create structured review documents:

```bash
python scripts/generate_review_files.py <pr_review_dir> --findings <findings_json> [--metadata <metadata_json>]
```

Creates in `pr_review_dir/`:

1. **`pr/human.md`** - Clean review for posting (no emojis, em-dashes, line numbers). This is the AI draft.
2. **`pr/notes.md`** - The reviewer's own notes outline. Created once and never overwritten.
3. **`pr/review.md`** - Detailed internal review with emojis and line numbers
4. **`pr/inline.md`** - Proposed inline comments with code snippets
5. **`.review_state.json`** - PR coordinates and the hash of the AI draft, used by the gate

`metadata.json` from `fetch_pr_data.py` is picked up automatically, so the
owner, repo, and PR number come from the real PR.

**Writing by hand from scratch**: if the user wants no AI draft at all, omit
`--findings`. `human.md` becomes a skeleton with `TODO(human)` placeholders,
and posting refuses while any placeholder remains.

**Re-running** refuses to overwrite a `human.md` the reviewer has edited
unless `--force` is passed. `notes.md` is never overwritten.

**Findings JSON structure**:
```json
{
  "summary": "Overall assessment of the PR...",
  "metadata": {
    "repository": "owner/repo",
    "number": 123,
    "title": "PR title",
    "author": "username",
    "head_branch": "feature",
    "base_branch": "main"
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
      "end_line": 43,
      "owner": "owner",
      "repo": "repo",
      "pr_number": 123
    }
  ]
}
```

### Step 4: Open and Write (mandatory human step)

Run `python scripts/review.py open <dir>`. It opens the files in a GUI editor
(`$HUMAN_PR_REVIEW_EDITOR`, else the first of `code`, `cursor`, `zed`, `subl`
found on PATH), or prints the paths if none is available. It never launches a
terminal editor, because that would hang inside an agent.

Then tell the user they have three ways to write the review:

1. **By hand** - edit or rewrite `pr/human.md` directly.
2. **From their notes** - write rough bullets in `pr/notes.md` and ask you to
   "draft from my notes".
3. **AI draft unedited** - only if they've read it and agree word for word,
   using `--as-is` at post time.

**NOTHING is posted until the user picks a post command in Step 5.**

**Why is this mandatory?** See
[`references/human_review_principles.md`](./references/human_review_principles.md).
Short answer: if the review is going to carry your name, a human (you) should
have put their judgement into it. The gate is a low-friction guardrail against
the ouroboros of agents-reviewing-agents.

#### Drafting from notes

When the user asks you to draft from their notes:

1. Read `pr/notes.md`, and `pr/review.md` for context.
2. Rewrite `pr/human.md` from the notes:
   - Keep every bullet the user wrote, in their order, as close to their
     wording as reads naturally. Turn fragments into sentences; don't change
     the meaning or soften or harden the tone.
   - Bullets tagged `[expand]` may be filled in with detail from
     `pr/review.md` (file, reason, suggested fix). Drop the tag.
   - Add **nothing** the notes don't mention. Points from `review.md` the
     user didn't include stay out.
   - Skip empty sections. Map sections to severity tags (`[blocking]`,
     `[important]`, `[question]`, `[nit]`, `[praise]`) using
     `references/human_review_principles.md`. Treat Concerns as
     `[important]` unless the user wrote "blocking".
   - Follow the `human.md` rules: no emojis, no em dashes, no line numbers.
3. Immediately run `python scripts/review.py record-draft <dir>`. This records
   that `human.md` came from the user's notes, which satisfies the gate. Only
   run `record-draft` right after drafting from notes - never otherwise.
4. Show the user the draft and ask them to read it before posting. Remind
   them that if they change `notes.md` again, they'll need to redraft or edit
   `human.md` directly.

### Step 5: Post

Ask which verdict the user wants if they haven't said, then run one of:

```bash
python scripts/review.py approve <dir>
python scripts/review.py request-changes <dir>   # alias: needs-changes
python scripts/review.py comment <dir>
```

Each one:
- Refuses unless `human.md` was edited after the AI last wrote it, or was
  drafted from the user's notes (and the notes haven't changed since), or
  `--as-is` was passed
- Refuses while `TODO(human)` placeholders remain
- Posts `pr/human.md` as the review body with a single
  `gh pr review --approve|--request-changes|--comment --body-file ...` call
- Records what was posted and refuses to post the same text twice without
  `--repost`

**Posting inline comments** (optional, after posting): review `pr/inline.md`
and run the provided commands for specific code comments.

### Step 6: Apply Review Criteria

Reference `references/review_criteria.md` for comprehensive checklist. Review against these categories:

| Category | Key Questions |
|----------|--------------|
| Functionality | Does code solve the problem? Bugs? Edge cases? |
| Readability | Clear code? Meaningful names? DRY? |
| Style | Follows linter rules? Consistent with codebase? |
| Performance | Efficient algorithms? Scalable? |
| Security | Vulnerabilities addressed? Secrets protected? |
| Testing | Tests exist? Cover happy paths and edge cases? |
| PR Quality | Focused scope? Clean commits? Clear description? |

**Priority markers for findings:**
- Blocker: Must be fixed before merge
- Important: Should be addressed
- Nit: Nice to have, optional
- Suggestion: Consider for future
- Question: Clarification needed
- Praise: Good work

**For detailed criteria:** Read `references/review_criteria.md`

## Reference Documentation

This skill includes comprehensive reference guides:

| Reference | Purpose |
|-----------|---------|
| `references/human_review_principles.md` | **How to phrase feedback**. Severity tags, question approach, suggest-don't-command, sandwich method, handling disagreements. |
| `references/review_criteria.md` | **What to look for**. Checklist covering functionality, security, testing, performance, etc. |
| `references/gh_cli_guide.md` | Quick reference for GitHub CLI commands |
| `references/scenarios.md` | Detailed workflows for common review scenarios |
| `references/troubleshooting.md` | Common issues and solutions |

## Scripts Reference

### `scripts/fetch_pr_data.py`

Automated PR data fetching and organization.

```bash
python scripts/fetch_pr_data.py <pr_url> [options]

Options:
  --output-dir DIR    Base output directory (default: /tmp)
  --no-clone         Skip cloning repository
```

### `scripts/generate_review_files.py`

Generate structured review files from analysis findings.

```bash
python scripts/generate_review_files.py <pr_review_dir> [--findings <findings_json>] [--metadata <metadata_json>] [--force]
```

**Creates:**
- `pr/review.md` - Detailed internal review
- `pr/human.md` - Clean review for posting
- `pr/inline.md` - Proposed inline comments with commands
- `pr/notes.md` - The reviewer's notes outline (never overwritten)
- `.review_state.json` - Gate state for `review.py`
- `REVIEW_READY.txt` - Summary of next steps

Omit `--findings` to get a blank `human.md` skeleton for a fully hand-written
review.

### `scripts/review.py`

Every action after the review files exist. Works from any agent or a plain
terminal.

```bash
python scripts/review.py open            <dir> [--editor CMD] [--print-only]
python scripts/review.py status          <dir>
python scripts/review.py record-draft    <dir>
python scripts/review.py approve         <dir> [--dry-run] [--as-is] [--repost]
python scripts/review.py request-changes <dir> [--dry-run] [--as-is] [--repost]
python scripts/review.py comment         <dir> [--dry-run] [--as-is] [--repost]
```

Exit code 2 means the gate refused. The message says why and what to do.

### `scripts/add_inline_comment.py`

Add inline code review comments to specific lines in PR.

```bash
python scripts/add_inline_comment.py <owner> <repo> <pr_number> <commit_id> <file_path> <line> "<comment>" [options]

Options:
  --side RIGHT|LEFT       Side of diff (default: RIGHT)
  --start-line N         Starting line for multi-line comment
  --start-side RIGHT|LEFT Starting side for multi-line comment
  --no-fallback          Fail instead of falling back to a regular PR comment
```

**Automatic fallback**: If the target line is outside the PR diff, the script
automatically posts a regular PR comment instead, prefixed with the file and
line context. Use `--no-fallback` to disable this and fail with an error.

## Best Practices

### Communication
- Frame feedback as suggestions, not criticism
- Explain why an issue matters, not just what is wrong
- Acknowledge excellent practices
- Prioritize blockers first, style issues last

### Review Efficiency
- Use scripts to automate data fetching and comment posting
- Reference `review_criteria.md` as checklist
- Focus: Critical issues > Important > Nice-to-have
- Review promptly (within 24 hours if possible)

### Inline Comments
- Reference exact lines and files
- Provide better alternatives
- Test inline comments on test PRs first
- Use sparingly to avoid overwhelming
- Lines outside the PR diff automatically fall back to regular PR comments

### PR Size Handling
- Large PRs (>400 lines): Suggest splitting
- Review in logical chunks
- Focus on architecture for large changes

**For detailed scenarios:** Read `references/scenarios.md`

## Quick Reference Commands

```bash
# Fetch PR data
python scripts/fetch_pr_data.py https://github.com/owner/repo/pull/123

# Open, check, post
python scripts/review.py open /tmp/PRs/repo/123
python scripts/review.py status /tmp/PRs/repo/123
python scripts/review.py approve /tmp/PRs/repo/123 --dry-run

# Add inline comment
python scripts/add_inline_comment.py owner repo 123 latest "src/app.py" 42 "Comment"

# View PR in browser
gh pr view 123 --repo owner/repo --web

# Check PR status
gh pr checks 123 --repo owner/repo

# View existing comments
gh api /repos/owner/repo/pulls/123/comments --jq '.[] | {path, line, body}'
```

## Tips for Effective Reviews

1. Start with context: Read PR description, linked issues, commit messages
2. Understand intent: Identify the problem being solved
3. Check tests first: Verify tests demonstrate the fix/feature
4. Look for patterns: Repeated issues suggest architecture problems
5. Consider alternatives: Evaluate simpler approaches
6. Think about maintenance: Assess future modification ease
7. Remember humans: Maintain kindness, respect, and constructive tone

**For troubleshooting:** Read `references/troubleshooting.md`

## Resources

- **Review Criteria**: `references/review_criteria.md`
- **gh CLI Guide**: `references/gh_cli_guide.md`
- **Scenarios**: `references/scenarios.md`
- **Troubleshooting**: `references/troubleshooting.md`
- **GitHub PR Review Docs**: https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/reviewing-changes-in-pull-requests
- **Google Engineering Practices**: https://google.github.io/eng-practices/review/
- **OWASP Top 10**: https://owasp.org/www-project-top-ten/
