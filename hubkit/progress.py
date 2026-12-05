"""
How far along each student's project is, shown as a Status badge on the board.

    ready         "Ready for review"  the student says it's done and ready to try
    in-progress   "In progress"       real code, but not marked ready
    just-started  "Just started"      placeholder only: doesn't do anything yet

Where the status comes from, first match wins:

    1. students.csv, `status` column    set by the instructor; overrides everything
    2. a status line in the README      set by the student, e.g. "Status: Ready for review"
    3. the code itself                  just-started if it's empty or trivially small,
                                        otherwise in-progress

The code check uses the scanner's codeStats (web/python/_pyhub/scan.py): a
project with no input(), no if/for/while and only a handful of statements is a
placeholder (a welcome message, an unused function).
"""
from __future__ import annotations

import re

STATES = ("ready", "in-progress", "just-started")

# The most a placeholder can contain; anything bigger, interactive or with logic is real work.
STUB_MAX_STATEMENTS = 12

# A status line: "Status: Ready for review", "**Status:** ready to review", "## Project status - In progress".
_STATUS_LINE = re.compile(r"^[\s#>*_\-]*(?:project\s+)?status[\s*_]*[:\-–—][\s*_]*(?P<value>.*)$", re.I)
_STATUS_HEADING = re.compile(r"^\s{0,3}#{1,6}\s*(?:project\s+)?status\s*:?\s*$", re.I)


def parse_state(text: str) -> str | None:
    """'Ready for review' -> 'ready', 'work in progress' -> 'in-progress', ... None if unrecognised."""
    t = re.sub(r"[^a-z]+", " ", (text or "").lower()).strip()
    if not t:
        return None
    if re.search(r"\bnot\b.*\bready\b", t) or re.search(r"\b(progress|wip|working|unfinished|draft)\b", t):
        return "in-progress"
    if re.search(r"\bready\b|\bdone\b|\bfinished\b|\bcomplete\b", t):
        return "ready"
    if re.search(r"\b(started|stub|placeholder|not started)\b", t):
        return "just-started"
    return None


def readme_state(readme_text: str) -> str | None:
    """The state a student declared in their README, if any."""
    lines = (readme_text or "").splitlines()
    for i, line in enumerate(lines):
        if _STATUS_HEADING.match(line):                       # "## Status" with the value below it
            following = next((l for l in lines[i + 1:] if l.strip()), "")
            state = parse_state(following)
        else:
            m = _STATUS_LINE.match(line)
            state = parse_state(m.group("value")) if m else None
        if state:
            return state
    return None


def code_state(stats: dict | None) -> str:
    if not stats or stats["statements"] == 0:
        return "just-started"
    if not stats["inputs"] and not stats["branches"] and stats["statements"] <= STUB_MAX_STATEMENTS:
        return "just-started"
    return "in-progress"


def project_status(roster_value: str, readme_text: str, project: dict | None) -> dict | None:
    """{"state", "source": "roster" | "readme" | "code"}, or None when there's no project yet."""
    roster_state = parse_state(roster_value)
    if roster_state:
        return {"state": roster_state, "source": "roster"}
    if project is None:
        return None
    state = readme_state(readme_text)
    if state:
        return {"state": state, "source": "readme"}
    return {"state": code_state(project.get("codeStats")), "source": "code"}
