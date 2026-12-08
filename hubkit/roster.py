"""
students.csv - the class roster the hub is organised around.

Columns (header row required):
    name               student's name as shown publicly: first name and last
                       initial ("Ada L."), never a full last name, because
                       this file and the board are published
    github_url         their project repository
    demo_video         YouTube link: short demo of the running program
    walkthrough_video  YouTube link: code walkthrough, or "same" when the demo video is also the
                       walkthrough (a walkthrough link in their README replaces it)
    status             optional override of the board's Status badge:
                       "ready", "in progress" or "just started" (see progress.py)
    title              optional project name shown on the board (default: the
                       repository's name)

Edit it in Excel/Sheets or a text editor. Extra columns are kept but ignored,
so new fields can be added later without breaking anything.
"""
from __future__ import annotations

import csv
import os
from dataclasses import dataclass, field

from . import paths
from .repos import RepoRef, parse_repo_url

COLUMNS = ("name", "github_url", "demo_video", "walkthrough_video", "status", "title")


def public_name(name: str) -> str:
    """'Ada Lovelace' -> 'Ada L.'; names that are already short are left alone."""
    parts = name.split()
    if len(parts) < 2:
        return name.strip()
    return "%s %s." % (parts[0], parts[-1].rstrip(".")[:1].upper())


@dataclass
class Student:
    name: str
    github_url: str = ""
    demo_video: str = ""
    walkthrough_video: str = ""
    status: str = ""
    title: str = ""
    extra: dict = field(default_factory=dict)     # unknown columns, preserved on save

    @property
    def repo(self) -> RepoRef | None:
        return parse_repo_url(self.github_url)


def load_roster(path: str = paths.ROSTER_PATH) -> list[Student]:
    if not os.path.isfile(path):
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        students = []
        for row in reader:
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
            if not row.get("name") and not row.get("github_url"):
                continue
            students.append(Student(
                name=row.pop("name", ""),
                github_url=row.pop("github_url", ""),
                demo_video=row.pop("demo_video", ""),
                walkthrough_video=row.pop("walkthrough_video", ""),
                status=row.pop("status", ""),
                title=row.pop("title", ""),
                extra=row,
            ))
    return students


def save_roster(students: list[Student], path: str = paths.ROSTER_PATH) -> None:
    extra_cols = []
    for s in students:
        extra_cols += [k for k in s.extra if k and k not in extra_cols and k not in COLUMNS]
    tmp = path + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(list(COLUMNS) + extra_cols)
        for s in students:
            writer.writerow([s.name, s.github_url, s.demo_video, s.walkthrough_video, s.status, s.title]
                            + [s.extra.get(k, "") for k in extra_cols])
    os.replace(tmp, path)


def find_by_name(students: list[Student], name: str) -> Student | None:
    """Match 'Ada Lovelace' or 'ada l.' to the roster's 'Ada L.'."""
    wanted = public_name(name).lower()
    return next((s for s in students if public_name(s.name).lower() == wanted), None)


def find_by_repo(students: list[Student], ref: RepoRef) -> Student | None:
    return next((s for s in students if s.repo and s.repo.key == ref.key), None)
