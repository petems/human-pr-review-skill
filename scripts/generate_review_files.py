#!/usr/bin/env python3
"""
Generate structured review files from PR analysis.

Creates:
- pr/review.md: Detailed review for internal use
- pr/human.md: Short, clean review for posting (no emojis, em-dashes, line numbers)
- pr/inline.md: List of inline comments with code snippets
- pr/notes.md: Your own notes outline (created once, never overwritten)
- .review_state.json: State read by review.py to enforce the human-touch gate

Without --findings, pr/human.md is a blank skeleton for writing by hand.

Usage:
    python generate_review_files.py <pr_review_dir> [--findings <findings_json>]

Examples:
    python generate_review_files.py /tmp/PRs/myrepo/123 --findings findings.json
    python generate_review_files.py /tmp/PRs/myrepo/123   # hand-written review
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review import (  # noqa: E402
    STATE_FILE, now_iso, resolve_repo, save_state, sha256_file,
)


def create_pr_directory(pr_review_dir: Path) -> Path:
    """Create the pr/ subdirectory for review files."""
    pr_dir = pr_review_dir / "pr"
    pr_dir.mkdir(parents=True, exist_ok=True)
    return pr_dir


def load_findings(findings_file: str) -> Dict[str, Any]:
    """
    Load review findings from JSON file.

    Expected structure:
    {
        "summary": "Overall assessment...",
        "blockers": [{
            "category": "Security",
            "issue": "SQL injection vulnerability",
            "file": "src/db/queries.py",
            "line": 45,
            "details": "Using string concatenation...",
            "fix": "Use parameterized queries",
            "code_snippet": "result = db.execute(...)"
        }],
        "important": [...],
        "nits": [...],
        "suggestions": [...],
        "questions": [...],
        "praise": [...],
        "inline_comments": [{
            "file": "src/app.py",
            "line": 42,
            "comment": "Consider edge case handling",
            "code_snippet": "def process(data):\n    return data.strip()",
            "start_line": 41,
            "end_line": 43
        }]
    }
    """
    with open(findings_file, 'r') as f:
        return json.load(f)


def generate_detailed_review(findings: Dict[str, Any], metadata: Dict[str, Any]) -> str:
    """Generate detailed review.md with full analysis."""

    review = f"""# Pull Request Review - Detailed Analysis

## PR Information

**Repository**: {metadata.get('repository', 'N/A')}
**PR Number**: #{metadata.get('number', 'N/A')}
**Title**: {metadata.get('title', 'N/A')}
**Author**: {metadata.get('author', 'N/A')}
**Branch**: {metadata.get('head_branch', 'N/A')} → {metadata.get('base_branch', 'N/A')}

## Summary

{findings.get('summary', 'No summary provided')}

"""

    # Add blockers
    blockers = findings.get('blockers', [])
    if blockers:
        review += "## 🔴 [blocking] Critical Issues\n\n"
        review += "**These MUST be fixed before merging.**\n\n"
        for i, blocker in enumerate(blockers, 1):
            review += f"### {i}. [blocking] {blocker.get('category', 'Issue')}: {blocker.get('issue', 'Unknown')}\n\n"
            if blocker.get('file'):
                review += f"**File**: `{blocker['file']}"
                if blocker.get('line'):
                    review += f":{blocker['line']}"
                review += "`\n\n"
            review += f"**Problem**: {blocker.get('details', 'No details')}\n\n"
            if blocker.get('fix'):
                review += f"**Solution**: {blocker['fix']}\n\n"
            if blocker.get('code_snippet'):
                review += f"**Current Code**:\n```\n{blocker['code_snippet']}\n```\n\n"
            review += "---\n\n"

    # Add important issues
    important = findings.get('important', [])
    if important:
        review += "## 🟡 [important] Issues\n\n"
        review += "**Should be addressed before merging.**\n\n"
        for i, issue in enumerate(important, 1):
            review += f"### {i}. [important] {issue.get('category', 'Issue')}: {issue.get('issue', 'Unknown')}\n\n"
            if issue.get('file'):
                review += f"**File**: `{issue['file']}"
                if issue.get('line'):
                    review += f":{issue['line']}"
                review += "`\n\n"
            review += f"**Impact**: {issue.get('details', 'No details')}\n\n"
            if issue.get('fix'):
                review += f"**Suggestion**: {issue['fix']}\n\n"
            if issue.get('code_snippet'):
                review += f"**Code**:\n```\n{issue['code_snippet']}\n```\n\n"
            review += "---\n\n"

    # Add nits
    nits = findings.get('nits', [])
    if nits:
        review += "## 🟢 [nit] Minor Issues\n\n"
        review += "**Nice to have, but not blocking.**\n\n"
        for i, nit in enumerate(nits, 1):
            review += f"{i}. [nit] **{nit.get('category', 'Style')}**: {nit.get('issue', 'Unknown')}\n"
            if nit.get('file'):
                review += f"   - File: `{nit['file']}`\n"
            if nit.get('details'):
                review += f"   - {nit['details']}\n"
            review += "\n"

    # Add suggestions
    suggestions = findings.get('suggestions', [])
    if suggestions:
        review += "## 💡 [suggestion] For future consideration\n\n"
        for i, suggestion in enumerate(suggestions, 1):
            review += f"{i}. {suggestion}\n"
        review += "\n"

    # Add learning notes
    learning = findings.get('learning', [])
    if learning:
        review += "## 📚 [learning] Notes\n\n"
        review += "**Educational context. No action required.**\n\n"
        for i, note in enumerate(learning, 1):
            review += f"{i}. {note}\n"
        review += "\n"

    # Add questions
    questions = findings.get('questions', [])
    if questions:
        review += "## ❓ [question] Clarifications needed\n\n"
        for i, question in enumerate(questions, 1):
            review += f"{i}. {question}\n"
        review += "\n"

    # Add praise
    praise = findings.get('praise', [])
    if praise:
        review += "## 🎉 [praise] Positive notes\n\n"
        for item in praise:
            review += f"- {item}\n"
        review += "\n"

    # Add overall recommendation
    review += "## Overall Recommendation\n\n"
    if blockers:
        review += "**Request Changes** - Critical issues must be addressed.\n"
    elif important:
        review += "**Request Changes** - Important issues should be fixed.\n"
    else:
        review += "**Approve** - Looks good! Minor nits can be addressed optionally.\n"

    return review


def generate_human_review(findings: Dict[str, Any], metadata: Dict[str, Any]) -> str:
    """
    Generate short, clean human.md for posting.

    Rules:
    - No emojis
    - No em dashes (use regular hyphens)
    - No code line numbers
    - Concise and professional
    """

    def clean_text(text: str) -> str:
        """Remove em-dashes and replace with regular hyphens."""
        if not text:
            return text
        # Replace em dash (—) with regular hyphen (-)
        # Also replace en dash (–) with regular hyphen
        return text.replace('—', '-').replace('–', '-')

    title = clean_text(metadata.get('title', 'N/A'))
    summary = clean_text(findings.get('summary', 'No summary provided'))

    review = f"""# Code Review

**PR #{metadata.get('number', 'N/A')}**: {title}

## Summary

{summary}

"""

    # Add blockers - no emojis, but keep bracketed [blocking] tag
    blockers = findings.get('blockers', [])
    if blockers:
        review += "## [blocking] Critical Issues - Must Fix\n\n"
        for i, blocker in enumerate(blockers, 1):
            # No emojis, no em dashes, no line numbers
            issue = clean_text(blocker.get('issue', 'Issue'))
            details = clean_text(blocker.get('details', 'No details'))
            fix = clean_text(blocker.get('fix', ''))

            review += f"{i}. [blocking] **{issue}**\n"
            if blocker.get('file'):
                # File path without line number
                review += f"   - File: `{blocker['file']}`\n"
            review += f"   - {details}\n"
            if fix:
                review += f"   - Fix: {fix}\n"
            review += "\n"

    # Add important issues
    important = findings.get('important', [])
    if important:
        review += "## [important] Issues - Should Fix\n\n"
        for i, issue_item in enumerate(important, 1):
            issue = clean_text(issue_item.get('issue', 'Issue'))
            details = clean_text(issue_item.get('details', 'No details'))
            fix = clean_text(issue_item.get('fix', ''))

            review += f"{i}. [important] **{issue}**\n"
            if issue_item.get('file'):
                review += f"   - File: `{issue_item['file']}`\n"
            review += f"   - {details}\n"
            if fix:
                review += f"   - Suggestion: {fix}\n"
            review += "\n"

    # Add nits - keep brief
    nits = findings.get('nits', [])
    if nits and len(nits) <= 3:  # Only include if few
        review += "## [nit] Minor Issues\n\n"
        for i, nit in enumerate(nits, 1):
            issue = clean_text(nit.get('issue', 'Issue'))
            review += f"{i}. [nit] {issue}"
            if nit.get('file'):
                review += f" in `{nit['file']}`"
            review += "\n"
        review += "\n"

    # Add praise
    praise = findings.get('praise', [])
    if praise:
        review += "## [praise] Positive Notes\n\n"
        for item in praise:
            clean_item = clean_text(item)
            review += f"- {clean_item}\n"
        review += "\n"

    # Add overall recommendation - no emojis
    if blockers:
        review += "## Recommendation\n\nRequest changes - critical issues need to be addressed before merging.\n"
    elif important:
        review += "## Recommendation\n\nRequest changes - please address the important issues listed above.\n"
    else:
        review += "## Recommendation\n\nApprove - the code looks good. Minor items can be addressed optionally.\n"

    return review


def generate_inline_comments_file(findings: Dict[str, Any]) -> str:
    """
    Generate inline.md with list of proposed inline comments.

    Includes code snippets with line number headers.
    """

    inline_comments = findings.get('inline_comments', [])

    if not inline_comments:
        return "# Inline Comments\n\nNo inline comments proposed.\n"

    content = "# Proposed Inline Comments\n\n"
    content += f"**Total Comments**: {len(inline_comments)}\n\n"
    content += "Review these before posting. Edit as needed.\n\n"
    content += "---\n\n"

    for i, comment in enumerate(inline_comments, 1):
        content += f"## Comment {i}\n\n"
        content += f"**File**: `{comment.get('file', 'unknown')}`\n"
        content += f"**Line**: {comment.get('line', 'N/A')}\n"

        if comment.get('start_line') and comment.get('end_line'):
            content += f"**Range**: Lines {comment['start_line']}-{comment['end_line']}\n"

        content += f"\n**Comment**:\n{comment.get('comment', 'No comment')}\n\n"

        if comment.get('code_snippet'):
            # Add line numbers in header
            start = comment.get('start_line', comment.get('line', 1))
            end = comment.get('end_line', comment.get('line', 1))

            if start == end:
                content += f"**Code (Line {start})**:\n"
            else:
                content += f"**Code (Lines {start}-{end})**:\n"

            content += f"```\n{comment['code_snippet']}\n```\n\n"

        # Add command to post this comment
        owner = comment.get('owner', 'OWNER')
        repo = comment.get('repo', 'REPO')
        pr_num = comment.get('pr_number', 'PR_NUM')

        content += "**Command to post**:\n```bash\n"
        content += f"python scripts/add_inline_comment.py {owner} {repo} {pr_num} latest \\\n"
        content += f"  \"{comment.get('file', 'file.py')}\" {comment.get('line', 42)} \\\n"
        content += f"  \"{comment.get('comment', 'comment')}\"\n"
        content += "```\n\n"
        content += "---\n\n"

    return content


NOTES_TEMPLATE = """# My notes - PR #{number}: {title}

<!--
This file is yours. The AI never overwrites it.

Write rough bullets in your own words, then either:
  * write pr/human.md yourself, using these as a guide, or
  * ask the agent to "draft from my notes". It will turn each bullet into
    prose in pr/human.md, keep your points and order, and add nothing else.

Tag a bullet with [expand] to let the agent flesh it out using its own
findings in pr/review.md, e.g.
  - [expand] retry logic in the auth client looks wrong
Untagged bullets are kept as close to your wording as possible.

Empty sections are skipped. Delete any you don't need.
-->

## Verdict
<!-- approve / request changes / comment, and why in one line -->
-

## Concerns
-

## Questions
-

## Nits
-

## Praise
-
"""


HUMAN_SKELETON = """## Summary

TODO(human): one paragraph on what this PR does and your overall take.

## [blocking] Issues

TODO(human): only real blockers. Delete this section if there are none.

## [important] Notes

TODO(human): should be addressed, open to discussion. Delete if none.

## [nit] / [suggestion]

TODO(human): optional polish. Delete if none.

## [praise]

TODO(human): at least one thing worth calling out, if there is one.
"""


def write_notes_template(pr_dir: Path, metadata: Dict[str, Any]) -> bool:
    """Create pr/notes.md if it doesn't exist. Never overwrites."""
    notes_file = pr_dir / "notes.md"
    if notes_file.exists():
        return False
    notes_file.write_text(NOTES_TEMPLATE.format(
        number=metadata.get('number', '?'),
        title=metadata.get('title', 'untitled'),
    ))
    return True


def load_metadata(pr_review_dir: Path, metadata_arg: str, findings: Dict[str, Any]) -> Dict[str, Any]:
    """Merge metadata from --metadata, <dir>/metadata.json, and findings."""
    metadata: Dict[str, Any] = {}
    for candidate in (metadata_arg, str(pr_review_dir / "metadata.json")):
        if candidate and os.path.exists(candidate):
            with open(candidate, 'r') as f:
                metadata = json.load(f)
            break
    for key, value in (findings.get('metadata') or {}).items():
        metadata.setdefault(key, value)
    # gh's metadata.json nests the author; flatten it for the templates.
    if isinstance(metadata.get('author'), dict):
        metadata['author'] = metadata['author'].get('login', 'N/A')
    metadata.setdefault('head_branch', metadata.get('headRefName', 'N/A'))
    metadata.setdefault('base_branch', metadata.get('baseRefName', 'N/A'))
    return metadata


def main():
    parser = argparse.ArgumentParser(
        description='Generate structured review files from PR analysis',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument('pr_review_dir', help='PR review directory path')
    parser.add_argument('--findings', help='JSON file with review findings. '
                        'Omit to get a blank skeleton you write entirely by hand.')
    parser.add_argument('--metadata', help='JSON file with PR metadata '
                        '(default: <pr_review_dir>/metadata.json from fetch_pr_data.py)')
    parser.add_argument('--force', action='store_true',
                        help='Overwrite pr/human.md even if you have edited it')

    args = parser.parse_args()

    try:
        pr_review_dir = Path(args.pr_review_dir).expanduser().resolve()
        findings = load_findings(args.findings) if args.findings else {}
        metadata = load_metadata(pr_review_dir, args.metadata, findings)
        repo_info = resolve_repo(metadata)
        metadata.setdefault('repository', f"{repo_info['owner']}/{repo_info['repo']}")
        if repo_info['number'] is not None:
            metadata.setdefault('number', repo_info['number'])

        pr_dir = create_pr_directory(pr_review_dir)
        human_file = pr_dir / "human.md"

        # Don't clobber a human.md the reviewer has already edited.
        state_path = pr_review_dir / STATE_FILE
        if human_file.exists() and state_path.exists() and not args.force:
            with open(state_path) as f:
                old_state = json.load(f)
            if sha256_file(human_file) != old_state.get('baseline', {}).get('human_sha256'):
                raise RuntimeError(
                    "pr/human.md has edits that aren't from the generator. "
                    "Re-run with --force to overwrite them."
                )

        print(f"📝 Generating review files in {pr_dir}...")

        if findings:
            review_text = generate_detailed_review(findings, metadata)
            human_text = generate_human_review(findings, metadata)
            source = "generated"
        else:
            review_text = ("# Pull Request Review\n\nNo AI analysis was run for this PR. "
                           "This review is written entirely by hand.\n")
            human_text = HUMAN_SKELETON
            source = "skeleton"

        (pr_dir / "review.md").write_text(review_text)
        print(f"✅ Created detailed review: {pr_dir / 'review.md'}")

        human_file.write_text(human_text)
        print(f"✅ Created human review ({source}): {human_file}")

        (pr_dir / "inline.md").write_text(generate_inline_comments_file(findings))
        print(f"✅ Created inline comments: {pr_dir / 'inline.md'}")

        if write_notes_template(pr_dir, metadata):
            print(f"✅ Created your notes outline: {pr_dir / 'notes.md'}")
        else:
            print(f"↩️  Kept your existing notes: {pr_dir / 'notes.md'}")

        state = {
            "owner": repo_info['owner'],
            "repo": repo_info['repo'],
            "number": metadata.get('number'),
            "url": repo_info['url'],
            "title": metadata.get('title'),
            "generated_at": now_iso(),
            "baseline": {
                "source": source,
                "human_sha256": sha256_file(human_file),
                "at": now_iso(),
            },
        }
        if state_path.exists():
            with open(state_path) as f:
                previous = json.load(f)
            state["posted"] = previous.get("posted", [])
        save_state(pr_review_dir, state)

        review_cmd = f"python {Path(__file__).parent / 'review.py'}"
        summary = f"""PR Review Files Generated
========================

Directory: {pr_review_dir}

Files:
- pr/human.md   - What gets posted under your name. {"AI draft - edit it." if findings else "Blank skeleton - write it."}
- pr/notes.md   - Yours. Rough bullets the agent can expand into human.md.
- pr/review.md  - The AI's full analysis, for reference.
- pr/inline.md  - Proposed inline comments (optional).

Next steps (say these to your agent, or run them yourself):
1. open             {review_cmd} open {pr_review_dir}
2. Write it: edit pr/human.md directly, OR write bullets in pr/notes.md and
   say "draft from my notes".
3. Post one of:
   approve          {review_cmd} approve {pr_review_dir}
   request-changes  {review_cmd} request-changes {pr_review_dir}
   comment          {review_cmd} comment {pr_review_dir}

Posting refuses until a human has touched the text: pr/human.md edited, or
drafted from your pr/notes.md. Use --as-is to post the AI draft unedited on
purpose. Nothing is posted until you choose one of the post commands.
"""
        (pr_review_dir / "REVIEW_READY.txt").write_text(summary)
        print(f"\n{summary}")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
