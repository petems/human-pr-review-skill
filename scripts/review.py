#!/usr/bin/env python3
"""
Open, check, and post a drafted PR review.

This is the one entry point for every review action. It works the same from
any agent harness (Claude Code, Codex, Cursor, Gemini CLI, ...) or from a plain
terminal with no AI involved, because it is a normal script rather than a
harness-specific slash command.

Commands:
    open             Open the review files in your editor.
    status           Show the review state and whether it is ready to post.
    record-draft     Record that pr/human.md was just drafted from pr/notes.md.
    approve          Post pr/human.md as an approving review.
    request-changes  Post pr/human.md as a "request changes" review.
                     (alias: needs-changes)
    comment          Post pr/human.md as a neutral review with no verdict.

The human-touch gate:
    approve / request-changes / comment refuse to post unless a human has
    touched the text. That means ONE of:
      * pr/human.md differs from the last AI-written version, or
      * pr/human.md was drafted from your own pr/notes.md (record-draft) and
        the notes haven't changed since, or
      * you pass --as-is to post the AI draft deliberately, unedited.

Usage:
    python review.py <command> [review_dir] [options]

    review_dir defaults to the current directory.

Examples:
    python review.py open /tmp/PRs/myrepo/123
    python review.py status /tmp/PRs/myrepo/123
    python review.py approve /tmp/PRs/myrepo/123 --dry-run
    python review.py request-changes /tmp/PRs/myrepo/123
"""

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

STATE_FILE = ".review_state.json"
HUMAN_FILE = Path("pr") / "human.md"
NOTES_FILE = Path("pr") / "notes.md"
REVIEW_FILE = Path("pr") / "review.md"
INLINE_FILE = Path("pr") / "inline.md"

# Placeholder text left in a skeleton human.md. Posting refuses while it remains.
PLACEHOLDER = "TODO(human)"

POST_EVENTS = {
    "approve": ("--approve", "approved"),
    "request-changes": ("--request-changes", "requested changes on"),
    "comment": ("--comment", "commented on"),
}
ALIASES = {"needs-changes": "request-changes"}

# Editors that run inside the terminal. Launching one from an agent harness
# (no TTY) would hang, so we never pick these automatically.
TERMINAL_EDITORS = {"vi", "vim", "nvim", "nano", "emacs", "micro", "helix", "hx", "kak", "ed"}


class GateError(Exception):
    """Raised when a review is not ready to be posted."""


# --------------------------------------------------------------------------
# State helpers (also imported by generate_review_files.py)
# --------------------------------------------------------------------------

def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path: Path) -> Optional[str]:
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_state(review_dir: Path) -> Dict[str, Any]:
    path = review_dir / STATE_FILE
    if not path.exists():
        raise GateError(
            f"No {STATE_FILE} in {review_dir}. Run generate_review_files.py "
            "for this PR first (or pass the right review directory)."
        )
    with open(path) as f:
        return json.load(f)


def save_state(review_dir: Path, state: Dict[str, Any]) -> None:
    with open(review_dir / STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)
        f.write("\n")


def notes_have_content(path: Path) -> bool:
    """True if notes.md has anything beyond the template scaffolding.

    Ignores HTML comments, headings, blank lines and empty bullets.
    """
    if not path.exists():
        return False
    text = re.sub(r"<!--.*?-->", "", path.read_text(), flags=re.DOTALL)
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if re.fullmatch(r"[-*+]\s*(\[[ xX]?\])?\s*", stripped):
            continue
        return True
    return False


def resolve_repo(metadata: Dict[str, Any]) -> Dict[str, Any]:
    """Work out owner/repo/number from findings metadata or gh metadata."""
    owner = metadata.get("owner")
    repo = metadata.get("repo")
    number = metadata.get("number")

    repository = metadata.get("repository")
    if (not owner or not repo) and isinstance(repository, str) and "/" in repository:
        owner, repo = repository.split("/", 1)

    url = metadata.get("url", "")
    match = re.match(r"https://github\.com/([^/]+)/([^/]+)/pull/(\d+)", url or "")
    if match:
        owner = owner or match.group(1)
        repo = repo or match.group(2)
        number = number or int(match.group(3))

    return {"owner": owner, "repo": repo, "number": number, "url": url or None}


# --------------------------------------------------------------------------
# Gate
# --------------------------------------------------------------------------

def check_gate(review_dir: Path, state: Dict[str, Any], as_is: bool) -> str:
    """Return a short reason the review may be posted, or raise GateError."""
    human = review_dir / HUMAN_FILE
    if not human.exists() or not human.read_text().strip():
        raise GateError(f"{HUMAN_FILE} is missing or empty - nothing to post.")

    if PLACEHOLDER in human.read_text():
        raise GateError(
            f"{HUMAN_FILE} still contains '{PLACEHOLDER}' placeholders. "
            "Fill them in or delete them before posting."
        )

    for key in ("owner", "repo", "number"):
        if not state.get(key):
            raise GateError(
                f"Unknown PR {key}. Re-run generate_review_files.py with "
                "--metadata pointing at the PR's metadata.json."
            )

    baseline = state.get("baseline", {})
    current = sha256_file(human)

    if current != baseline.get("human_sha256"):
        return "pr/human.md was edited after the AI last wrote it"

    if baseline.get("source") == "notes":
        if sha256_file(review_dir / NOTES_FILE) == baseline.get("notes_sha256"):
            return "pr/human.md was drafted from your own pr/notes.md"
        raise GateError(
            "pr/notes.md changed after pr/human.md was drafted from it. "
            "Redraft from your notes, or edit pr/human.md directly."
        )

    if as_is:
        return "--as-is: posting the AI draft unedited, by explicit choice"

    raise GateError(
        "pr/human.md is exactly what the AI drafted and you haven't touched it.\n"
        "This review will carry your name, so it should contain your judgement.\n"
        "Do one of:\n"
        "  * edit pr/human.md so it sounds like you, or\n"
        "  * write bullets in pr/notes.md and ask the agent to draft from them, or\n"
        "  * re-run with --as-is if you've read it and genuinely agree word for word."
    )


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------

def pick_editor(explicit: Optional[str]) -> Optional[List[str]]:
    candidates = [explicit, os.environ.get("HUMAN_PR_REVIEW_EDITOR")]
    for value in candidates:
        if value:
            return shlex.split(value)
    for gui in ("code", "cursor", "zed", "subl"):
        if shutil.which(gui):
            return [gui]
    for var in ("VISUAL", "EDITOR"):
        value = os.environ.get(var)
        if value and Path(shlex.split(value)[0]).name not in TERMINAL_EDITORS:
            return shlex.split(value)
    return None


def cmd_open(review_dir: Path, args: argparse.Namespace) -> int:
    state = load_state(review_dir)
    files = [review_dir / p for p in (NOTES_FILE, HUMAN_FILE, REVIEW_FILE, INLINE_FILE)]
    files = [f for f in files if f.exists()]

    editor = pick_editor(args.editor)
    if editor and not args.print_only:
        command = editor + [str(review_dir)] + [str(f) for f in files]
        try:
            subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"Opened in {editor[0]}.")
        except OSError as e:
            print(f"Could not launch {editor[0]}: {e}", file=sys.stderr)
            editor = None
    if not editor or args.print_only:
        print("Open these files in your editor:")
    for f in files:
        print(f"  {f}")

    state["opened_at"] = now_iso()
    save_state(review_dir, state)

    print(
        "\nWhat to do next:\n"
        "  * pr/human.md is what gets posted under your name. Edit it, rewrite it,\n"
        "    or replace it entirely.\n"
        "  * Or write rough bullets in pr/notes.md and ask the agent to\n"
        "    \"draft from my notes\" - it will expand them into pr/human.md.\n"
        "  * pr/review.md is the AI's full analysis, for reference only.\n"
        "Then: approve / request-changes / comment."
    )
    return 0


def cmd_status(review_dir: Path, args: argparse.Namespace) -> int:
    state = load_state(review_dir)
    pr = f"{state.get('owner')}/{state.get('repo')}#{state.get('number')}"
    print(f"PR:          {pr}")
    if state.get("title"):
        print(f"Title:       {state['title']}")
    print(f"Draft from:  {state.get('baseline', {}).get('source', 'unknown')}")
    print(f"Opened:      {state.get('opened_at') or 'not yet'}")
    print(f"Notes:       {'has content' if notes_have_content(review_dir / NOTES_FILE) else 'empty'}")
    posted = state.get("posted") or []
    if posted:
        last = posted[-1]
        print(f"Posted:      {last['event']} at {last['at']}")
    try:
        reason = check_gate(review_dir, state, as_is=False)
        print(f"Ready:       yes - {reason}")
    except GateError as e:
        first_line = str(e).splitlines()[0]
        print(f"Ready:       no - {first_line}")
    return 0


def cmd_record_draft(review_dir: Path, args: argparse.Namespace) -> int:
    state = load_state(review_dir)
    notes = review_dir / NOTES_FILE
    if not notes_have_content(notes):
        raise GateError(
            "pr/notes.md has no content of its own, so there is nothing to "
            "draft from. Write your bullets in pr/notes.md first."
        )
    if not (review_dir / HUMAN_FILE).exists():
        raise GateError("pr/human.md does not exist - write the draft first.")
    state["baseline"] = {
        "source": "notes",
        "human_sha256": sha256_file(review_dir / HUMAN_FILE),
        "notes_sha256": sha256_file(notes),
        "at": now_iso(),
    }
    save_state(review_dir, state)
    print("Recorded: pr/human.md was drafted from pr/notes.md.")
    print("Read it through before posting - it should still sound like you.")
    return 0


def cmd_post(review_dir: Path, args: argparse.Namespace, event: str) -> int:
    state = load_state(review_dir)
    flag, verb = POST_EVENTS[event]

    reason = check_gate(review_dir, state, args.as_is)

    already = [p for p in state.get("posted") or [] if p.get("human_sha256") == sha256_file(review_dir / HUMAN_FILE)]
    if already and not args.repost:
        raise GateError(
            f"This exact pr/human.md was already posted ({already[-1]['event']} at "
            f"{already[-1]['at']}). Pass --repost to post it again."
        )

    repo_spec = f"{state['owner']}/{state['repo']}"
    command = [
        "gh", "pr", "review", str(state["number"]),
        "--repo", repo_spec,
        flag,
        "--body-file", str(review_dir / HUMAN_FILE),
    ]

    print(f"Gate passed: {reason}")
    if args.dry_run:
        print("Dry run - would run:")
        print("  " + shlex.join(command))
        return 0

    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr.strip() or result.stdout.strip(), file=sys.stderr)
        print(f"Posting failed (gh exited {result.returncode}). Nothing was recorded.", file=sys.stderr)
        return result.returncode

    state.setdefault("posted", []).append({
        "event": event,
        "at": now_iso(),
        "human_sha256": sha256_file(review_dir / HUMAN_FILE),
        "as_is": bool(args.as_is),
    })
    save_state(review_dir, state)
    print(f"Done: {verb} {repo_spec}#{state['number']} with pr/human.md as the review body.")
    if state.get("url"):
        print(state["url"])
    if (review_dir / INLINE_FILE).exists():
        print("Inline comments (optional) are in pr/inline.md.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Open, check, and post a drafted PR review.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_dir(p: argparse.ArgumentParser) -> None:
        p.add_argument("review_dir", nargs="?", default=".", help="PR review directory (default: .)")

    p_open = sub.add_parser("open", help="Open the review files in your editor")
    add_dir(p_open)
    p_open.add_argument("--editor", help="Editor command (default: $HUMAN_PR_REVIEW_EDITOR, then code/cursor/zed/subl)")
    p_open.add_argument("--print-only", action="store_true", help="Just print the file paths")

    add_dir(sub.add_parser("status", help="Show review state and whether it's ready to post"))
    add_dir(sub.add_parser("record-draft", help="Record that human.md was drafted from notes.md"))

    for name in ("approve", "request-changes", "needs-changes", "comment"):
        help_text = {
            "approve": "Post human.md and approve",
            "request-changes": "Post human.md and request changes",
            "needs-changes": "Alias for request-changes",
            "comment": "Post human.md as a neutral review",
        }[name]
        p = sub.add_parser(name, help=help_text)
        add_dir(p)
        p.add_argument("--as-is", action="store_true", help="Post the AI draft unedited, deliberately")
        p.add_argument("--dry-run", action="store_true", help="Check the gate and print the gh command without posting")
        p.add_argument("--repost", action="store_true", help="Allow posting the same text a second time")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    command = ALIASES.get(args.command, args.command)
    review_dir = Path(args.review_dir).expanduser().resolve()

    try:
        if command == "open":
            return cmd_open(review_dir, args)
        if command == "status":
            return cmd_status(review_dir, args)
        if command == "record-draft":
            return cmd_record_draft(review_dir, args)
        return cmd_post(review_dir, args, command)
    except GateError as e:
        print(f"Not posted.\n{e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
