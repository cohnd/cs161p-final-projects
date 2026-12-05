"""
Projects handed in as a .zip, for students who couldn't push to GitHub.

    python hub.py import-zip Downloads/project.zip --name "Student Name"

unpacks the zip into projects/zip-<student-name>/. Unlike the cloned
repositories, these folders are committed with the hub (see .gitignore),
because there is nowhere else to fetch them from. The manifest links the
folder to the student by name; if the student later gets a repository
working, the cloned repository takes precedence.

Each folder holds a small INFO_FILE recording where it came from; the
scanner hides it from the project's files.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import posixpath
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass

from . import paths
from .shared import scan

PREFIX = "zip-"
INFO_FILE = scan.UPLOAD_INFO_FILE


class UploadError(Exception):
    """The zip can't be imported; the message says why."""


@dataclass
class ImportResult:
    folder: str
    files: int
    py_files: int
    dropped: int          # entries left out (__MACOSX, __pycache__, .git, ...)
    replaced: bool        # an earlier upload for this student was replaced


def folder_for(student_name: str) -> str:
    """'Kimo Kainoa' -> 'zip-kimo-kainoa'."""
    slug = re.sub(r"[^a-z0-9]+", "-", student_name.lower()).strip("-")
    return PREFIX + (slug or "student")


def is_upload(project_dir: str) -> bool:
    return os.path.isfile(os.path.join(project_dir, INFO_FILE))


def read_info(project_dir: str) -> dict | None:
    """The INFO_FILE contents, or None if the folder isn't an upload."""
    try:
        with open(os.path.join(project_dir, INFO_FILE), encoding="utf-8") as f:
            info = json.load(f)
    except (OSError, ValueError):
        return None
    return info if isinstance(info, dict) else None


def _keep(path: str) -> bool:
    """Leave out the same clutter the scanner ignores (OS files, caches, VCS, venvs)."""
    parts = path.split("/")
    if any(p in scan.SKIP_DIRS for p in parts[:-1]):
        return False
    name = parts[-1]
    return name not in scan.SKIP_FILE_NAMES and posixpath.splitext(name)[1].lower() not in scan.SKIP_FILE_EXTS


def _members(zf: zipfile.ZipFile) -> tuple[list[tuple[zipfile.ZipInfo, str]], int]:
    """[(info, safe relative path)] for the files worth keeping, and how many were dropped."""
    kept, dropped = [], 0
    for info in zf.infolist():
        if info.is_dir():
            continue
        path = posixpath.normpath(info.filename.replace("\\", "/"))
        if path.startswith(("/", "../")) or path == ".." or re.match(r"^[A-Za-z]:", path):
            raise UploadError("unsafe path in zip: %s" % info.filename)
        if _keep(path):
            kept.append((info, path))
        else:
            dropped += 1
    return kept, dropped


def _strip_wrapper_folders(members):
    """Zipping a folder puts everything under 'FolderName/'; remove such single top folders."""
    while members and all("/" in p for _, p in members):
        tops = {p.split("/", 1)[0] for _, p in members}
        if len(tops) != 1:
            break
        members = [(i, p.split("/", 1)[1]) for i, p in members]
    return members


def import_zip(zip_path: str, student_name: str, title: str = "",
               projects_dir: str | None = None) -> ImportResult:
    """Unpack zip_path into <projects_dir>/zip-<student>/, replacing any earlier upload."""
    projects_dir = projects_dir or paths.PROJECTS_DIR
    if not zipfile.is_zipfile(zip_path):
        raise UploadError("not a zip file: %s" % zip_path)

    with zipfile.ZipFile(zip_path) as zf:
        members, dropped = _members(zf)
        members = _strip_wrapper_folders(members)
        if not members:
            raise UploadError("the zip has no files in it (after leaving out caches and system files)")
        total = sum(i.file_size for i, _ in members)
        if total > scan.MAX_TOTAL_BYTES:
            raise UploadError("the zip unpacks to %d MB; the limit is %d MB"
                               % (total // 2**20, scan.MAX_TOTAL_BYTES // 2**20))

        # Unpack next to the destination, then swap it in, so a failure leaves the old upload intact.
        os.makedirs(projects_dir, exist_ok=True)
        staging = tempfile.mkdtemp(prefix=".import-", dir=projects_dir)
        try:
            for info, rel in members:
                target = os.path.join(staging, *rel.split("/"))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with zf.open(info) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
            with open(os.path.join(staging, INFO_FILE), "w", encoding="utf-8") as f:
                json.dump({
                    "student": student_name,
                    "title": title,
                    "zipFile": os.path.basename(zip_path),
                    "imported": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                }, f, indent=1)

            folder = folder_for(student_name)
            dest = os.path.join(projects_dir, folder)
            replaced = os.path.exists(dest)
            if replaced:
                shutil.rmtree(dest)
            os.replace(staging, dest)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise

    py_files = sum(1 for _, p in members if p.lower().endswith((".py", ".ipynb")))
    return ImportResult(folder, len(members), py_files, dropped, replaced)
