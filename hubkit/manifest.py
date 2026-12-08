"""
Builds projects.json, the single data file the web pages read.

Shape (bump MANIFEST_VERSION when it changes incompatibly):

    {
      "version": 1,
      "generated": "2026-12-04T20:15:00-08:00",
      "students": [                      # from students.csv, in roster order
        {"name", "repoUrl", "demoVideo", "walkthroughVideo",
         "videoSources",                 # {"demoVideo": "roster" | "readme" | "demo", ...} for links present
         "videoNotes",                   # README video problems worth a look (see videos.py)
         "status",                       # {"state", "source"} or null; see progress.py
         "projectId"}                    # folder in projects/: their cloned repository,
                                         # else their uploaded zip, else null
      ],
      "projects": [                      # every folder in projects/
        {"id", "title", "example",
         "source",                       # "git" (cloned), "zip" (uploaded) or "local"
         "upload",                       # {"zipFile", "imported"} for zip uploads, else null
         "repoUrl", "owner", "updated",
         "entry", "entryDetected", "entries", "cwd", "packages",
         "pyFiles", "imports", "requirements", "requirementsFile",
         "warnings", "usesInput", "codeStats", "readme", "summary", "totalBytes",
         "files": [{"path", "size"}], "skipped": [{"path", "reason"}]}
      ]
    }
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re

from . import paths, progress, uploads, videos
from .repos import last_commit_date, origin_url, parse_repo_url
from .roster import load_roster
from .settings import load_project_settings
from .shared import scan

MANIFEST_VERSION = 1


def humanize(slug: str) -> str:
    """'network-device-inventory' -> 'Network Device Inventory'; 'RockPaperSword' is left alone."""
    words = re.split(r"[-_\s]+", slug.strip("-_ "))
    return " ".join(w[:1].upper() + w[1:] if w.islower() else w for w in words if w) or slug


def describe_project(folder: str, settings: dict) -> dict:
    """Everything the web pages need to list and run one project folder."""
    pdir = os.path.join(paths.PROJECTS_DIR, folder)
    info = scan.scan_project(pdir)
    repo_url = origin_url(pdir)
    ref = parse_repo_url(repo_url) if repo_url else None
    upload = uploads.read_info(pdir)
    if upload:
        source = "zip"
        default_title = upload.get("title") or humanize(os.path.splitext(upload.get("zipFile") or folder)[0])
    else:
        source = "git" if repo_url else "local"
        default_title = humanize(ref.name if ref else folder)
    entry = settings.get("entry") if settings.get("entry") in info["entries"] else info["entry"]
    return {
        "id": folder,
        "title": settings.get("title") or default_title,
        "example": folder.startswith("_"),
        "source": source,
        "upload": {"zipFile": upload.get("zipFile"), "imported": upload.get("imported")} if upload else None,
        "repoUrl": repo_url,
        "owner": ref.owner if ref else None,
        "updated": (upload.get("imported") if upload else None) or last_commit_date(pdir),
        "entry": entry,
        "entryDetected": info["entry"],
        "entries": info["entries"],
        "cwd": settings.get("cwd", "entry"),
        "packages": list(settings.get("packages", [])),
        "pyFiles": info["pyFiles"],
        "imports": info["imports"],
        "requirements": info["requirements"],
        "requirementsFile": info["requirementsFile"],
        "warnings": info["warnings"],
        "usesInput": info["usesInput"],
        "codeStats": info["codeStats"],
        "readme": info["readme"],
        "summary": info["summary"],
        "totalBytes": info["totalBytes"],
        "files": info["files"],
        "skipped": info["skipped"],
    }


def readme_text(project: dict | None) -> str:
    if not project or not project.get("readme"):
        return ""
    try:
        return scan.read_text(os.path.join(paths.PROJECTS_DIR, project["id"], project["readme"])) or ""
    except OSError:
        return ""


SAME_VIDEO = "same"      # walkthrough_video value: "my demo video is also my walkthrough"


def student_videos(student, readme: str) -> tuple[dict, dict, list]:
    """Demo/walkthrough links: students.csv first, then the project's README.

    A walkthrough_video of "same" counts the demo as the walkthrough until the README
    has a walkthrough link of its own, which then takes over.
    """
    shared = student.walkthrough_video.strip().lower() == SAME_VIDEO
    links = {"demoVideo": student.demo_video or None,
             "walkthroughVideo": None if shared else (student.walkthrough_video or None)}
    sources = {k: "roster" for k, v in links.items() if v}
    found = videos.find_videos(readme)
    for kind, url in found.videos.items():
        if not links[kind]:
            links[kind] = url
            sources[kind] = "readme"
    if shared and not links["walkthroughVideo"] and links["demoVideo"]:
        links["walkthroughVideo"] = links["demoVideo"]
        sources["walkthroughVideo"] = "demo"
    return links, sources, found.notes


def student_project_ids(student, by_repo: dict, project_ids: set) -> list[str]:
    """Folders that hold this student's work: their cloned repository, and/or a zip they handed in."""
    found = []
    ref = student.repo
    if ref:
        folder = by_repo.get(ref.key) or (ref.folder_name if ref.folder_name in project_ids else None)
        if folder:
            found.append(folder)               # a clone (with or without git metadata)
    zip_folder = uploads.folder_for(student.name)
    if zip_folder in project_ids:
        found.append(zip_folder)               # handed in as a zip
    return found


def newest(by_id: dict, ids: list[str]) -> str | None:
    """The most recently updated of these projects (a repository only replaces a zip once it has newer commits)."""
    def when(project_id):
        try:
            return _dt.datetime.fromisoformat(by_id[project_id]["updated"]).timestamp()
        except (TypeError, ValueError):
            return 0.0
    return max(ids, key=when, default=None)    # ties keep the first, the repository


def build_manifest() -> dict:
    settings = load_project_settings()
    projects = []
    if os.path.isdir(paths.PROJECTS_DIR):
        for folder in sorted(os.listdir(paths.PROJECTS_DIR), key=str.lower):
            if folder.startswith(".") or not os.path.isdir(os.path.join(paths.PROJECTS_DIR, folder)):
                continue
            proj_settings = settings.get(folder, {})
            if not proj_settings.get("hidden"):
                projects.append(describe_project(folder, proj_settings))

    by_repo = {}
    for p in projects:
        ref = parse_repo_url(p["repoUrl"]) if p["repoUrl"] else None
        if ref:
            by_repo[ref.key] = p["id"]

    by_id = {p["id"]: p for p in projects}
    project_ids = set(by_id)
    students = []
    superseded = set()                            # a student's other folder, once the newer one is chosen
    for s in load_roster():
        ref = s.repo
        candidates = student_project_ids(s, by_repo, project_ids)
        project_id = newest(by_id, candidates)
        superseded.update(c for c in candidates if c != project_id)
        project = by_id.get(project_id)
        if project and s.title:
            project["title"] = s.title                # students.csv overrides the default title
        readme = readme_text(project)
        links, sources, notes = student_videos(s, readme)
        students.append({
            "name": s.name,
            "repoUrl": ref.web_url if ref else (s.github_url or None),
            **links,
            "videoSources": sources,
            "videoNotes": notes,
            "status": progress.project_status(s.status, readme, project),
            "projectId": project_id,
        })

    projects = [p for p in projects if p["id"] not in superseded]    # one row per student, not two

    return {
        "version": MANIFEST_VERSION,
        "generated": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "students": students,
        "projects": projects,
    }


def write_manifest(manifest: dict | None = None) -> dict:
    manifest = manifest if manifest is not None else build_manifest()
    tmp = paths.MANIFEST_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
    os.replace(tmp, paths.MANIFEST_PATH)
    return manifest
