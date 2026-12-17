# Troubleshooting Guide

Common issues and solutions for the PR Reviewer skill.

## gh CLI Not Found

Install GitHub CLI: https://cli.github.com/

```bash
# macOS
brew install gh

# Linux
sudo apt install gh  # or yum, dnf, etc.

# Authenticate
gh auth login
```

## Permission Denied Errors

Check authentication:

```bash
gh auth status
gh auth refresh -s repo
```

## Invalid PR URL

Ensure URL format: `https://github.com/owner/repo/pull/NUMBER`

## Line Number Mismatch in Diff

Inline comment line numbers are **relative to the diff**, not absolute file positions.
Use `gh pr diff <number>` to see diff line numbers.

## Rate Limit Errors

```bash
# Check rate limit
gh api /rate_limit

# Authenticated users get higher limits
gh auth login
```

## "Not posted" from review.py

Exit code 2 means the human-touch gate refused. The message says why:

| Message | Fix |
|---------|-----|
| `human.md is exactly what the AI drafted` | Edit `pr/human.md`, or write `pr/notes.md` and draft from it, or pass `--as-is` deliberately |
| `notes.md changed after human.md was drafted` | Redraft from notes, or edit `pr/human.md` directly |
| `still contains 'TODO(human)'` | Fill in or delete the skeleton placeholders |
| `No .review_state.json` | Run `generate_review_files.py` first, or pass the right directory |
| `Unknown PR owner/repo/number` | Re-run the generator with `--metadata <dir>/metadata.json` |
| `already posted` | Pass `--repost` if you really want to post it again |

## "Can't approve your own pull request"

GitHub doesn't let you approve or request changes on your own PR. Use
`review.py comment` instead.

## review.py open does nothing visible

No GUI editor was found. Set `HUMAN_PR_REVIEW_EDITOR` (e.g. `code`, `cursor`,
`idea`) or pass `--editor`. Terminal editors are never auto-picked because
they'd hang inside an agent.

## Common Error Patterns

| Error | Cause | Solution |
|-------|-------|----------|
| 401 Unauthorized | Token expired | Run `gh auth refresh` |
| 403 Forbidden | Missing scope | Run `gh auth refresh -s repo` |
| 404 Not Found | Private repo access | Verify repo permissions |
| 422 Unprocessable | Invalid request | Check command arguments |
