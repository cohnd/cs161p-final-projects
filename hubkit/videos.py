"""
Demo and walkthrough videos found in a student's README.

Students are asked to put two YouTube links in their README: a demo of the
running program and a code walkthrough. find_videos() picks them out so the
board fills itself in on every refresh. Links in students.csv always take
precedence (see manifest.py), so a wrong guess can be corrected there.

Only YouTube counts. Every common form of a YouTube link is recognised and
rewritten to one canonical form:

    https://www.youtube.com/watch?v=ID      (also m., music., extra parameters)
    https://youtu.be/ID?si=...              (the Share button)
    https://www.youtube.com/shorts/ID
    https://www.youtube.com/live/ID
    https://www.youtube.com/embed/ID        (also youtube-nocookie.com)
    https://www.youtube.com/v/ID

Which link is which comes from the words near it: "demo" or "walkthrough"
(and similar). Looked for, in order: the text just before the link on its line
(e.g. the [Code Demo] of a Markdown link), the rest of that line, the
line above, and the nearest heading above. If no link is labelled and there
are exactly two, they're taken as demo then walkthrough, the order the
assignment asks for. Anything else unlabelled is reported, not guessed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_ID = r"(?P<id>[A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])"
_YOUTUBE = re.compile(
    r"(?:https?://)?(?:"
    r"(?:www\.|m\.|music\.)?youtube\.com/(?:watch/?\?(?:[^\s)\]>\"']*?&(?:amp;)?)?v=|shorts/|live/|embed/|v/)"
    r"|(?:www\.)?youtube-nocookie\.com/embed/"
    r"|youtu\.be/"
    r")" + _ID + r"[^\s)\]>\"'<]*",
    re.IGNORECASE,
)

KINDS = ("demoVideo", "walkthroughVideo")
_KEYWORDS = {
    "demoVideo": re.compile(r"\bdemo(?:nstration)?s?\b|\bdemonstrat", re.IGNORECASE),
    "walkthroughVideo": re.compile(
        r"\bwalk[\s-]?through|\bwalk[\s-]?thru|\bcode\s+(?:review|explanation|tour)|\bexplain", re.IGNORECASE),
}


def canonical(url: str) -> str | None:
    """Any YouTube link -> https://www.youtube.com/watch?v=ID; None if it isn't one."""
    m = _YOUTUBE.search(url or "")
    return "https://www.youtube.com/watch?v=" + m.group("id") if m else None


@dataclass
class Found:
    videos: dict = field(default_factory=dict)       # kind -> canonical URL
    notes: list = field(default_factory=list)        # things a person should look at


def _kind_of(text: str) -> str | None:
    """The kind named in text, or None if it names neither or both."""
    hits = [k for k in KINDS if _KEYWORDS[k].search(text)]
    return hits[0] if len(hits) == 1 else None


def find_videos(readme_text: str) -> Found:
    lines = (readme_text or "").splitlines()
    links = []                                       # (canonical url, kind or None), in reading order
    heading = ""
    for i, line in enumerate(lines):
        if re.match(r"^\s{0,3}#{1,6}\s*\S", line):
            heading = line
        matches = list(_YOUTUBE.finditer(line))
        prev = lines[i - 1] if i and not _YOUTUBE.search(lines[i - 1]) else ""
        for j, m in enumerate(matches):
            before = line[matches[j - 1].end() if j else 0:m.start()]
            after = line[m.end():matches[j + 1].start() if j + 1 < len(matches) else len(line)]
            kind = None
            for context in (before, after if len(matches) == 1 else "", prev, heading):
                kind = _kind_of(context)
                if kind:
                    break
            links.append(("https://www.youtube.com/watch?v=" + m.group("id"), kind))

    found = Found()
    unlabelled = []
    for url, kind in links:
        if kind is None:
            if url not in unlabelled and url not in found.videos.values():
                unlabelled.append(url)
        elif kind not in found.videos:
            found.videos[kind] = url
        elif found.videos[kind] != url:
            found.notes.append("more than one %s link; using the first" % _label(kind))

    if not found.videos and len(unlabelled) == 2:
        found.videos = dict(zip(KINDS, unlabelled))
        found.notes.append("links aren't labelled demo/walkthrough; assumed demo first")
    elif unlabelled:
        found.notes.append("%d YouTube link(s) not labelled demo or walkthrough" % len(unlabelled))
    return found


def _label(kind: str) -> str:
    return "demo" if kind == "demoVideo" else "walkthrough"
