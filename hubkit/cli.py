"""
Command line for the hub:  python hub.py <command>

    serve   start the local web server and open the hub (default command)
    sync    clone every repository listed in students.csv (--update also pulls)
    add     add a student/repository to students.csv and clone it
    import-zip  add a project a student handed in as a .zip (no GitHub repository)
    build   rebuild projects.json and print a summary of every project

Each command is a small function below; add new ones the same way.
"""
from __future__ import annotations

import argparse
import difflib
import os
import sys

from . import paths, repos, uploads
from .manifest import write_manifest
from .roster import Student, find_by_name, find_by_repo, load_roster, public_name, save_roster


# ---------------------------------------------------------------- helpers ----

def clone_or_update(ref: repos.RepoRef, update: bool) -> bool:
    """Clone into projects/<owner>-<repo>; if it's already there, optionally pull."""
    dest = os.path.join(paths.PROJECTS_DIR, ref.folder_name)
    if os.path.isdir(os.path.join(dest, ".git")):
        if not update:
            print("= %-40s already cloned" % ref.folder_name, flush=True)
            return True
        print("* %-40s pulling latest" % ref.folder_name, flush=True)
        return repos.pull(dest)
    if os.path.exists(dest):
        print("! projects/%s exists but isn't a git clone; skipped" % ref.folder_name, flush=True)
        return False
    print("+ %-40s cloning %s" % (ref.folder_name, ref.web_url), flush=True)
    return repos.clone(ref, dest)


def print_summary(manifest: dict) -> None:
    projects = {p["id"]: p for p in manifest["projects"]}
    print("\nStudents (%d)" % len(manifest["students"]))
    for s in manifest["students"]:
        p = projects.get(s["projectId"])
        if p:
            state = ("runs %s" % p["entry"]) if p["entry"] else "no Python files"
            if p["source"] == "zip":
                state += " (zip)"
            if s["status"]:
                state = "%-12s %s" % (s["status"]["state"], state)
        else:
            state = "NOT CLONED" if s["repoUrl"] else "no repository yet"
        parts = []
        for label, key in (("demo", "demoVideo"), ("walkthrough", "walkthroughVideo")):
            source = s["videoSources"].get(key)
            parts.append("%s %s" % (label, "(from README)" if source == "readme" else "ok" if source else "missing"))
        videos = ", ".join(parts)
        print("  %-14s %-46s %s" % (s["name"], state, videos))
    for s in manifest["students"]:
        for note in s["videoNotes"]:
            print("  note: %s's README: %s" % (s["name"], note))
    linked = {s["projectId"] for s in manifest["students"]}
    others = [p for p in manifest["projects"] if p["id"] not in linked]
    if others:
        print("\nOther projects (%d)" % len(others))
        for p in others:
            print("  %-34s runs %s" % (p["id"], p["entry"] or "(no Python files)"))
    for p in manifest["projects"]:
        for w in p["warnings"]:
            print("  note: %s uses %s - %s" % (p["id"], w["module"], w["message"]))
    print("\nWrote %s" % os.path.relpath(paths.MANIFEST_PATH))


# --------------------------------------------------------------- commands ----

def cmd_serve(args) -> int:
    from .server import serve
    os.makedirs(paths.PROJECTS_DIR, exist_ok=True)
    print_summary(write_manifest())
    serve(args.host, args.port, open_browser=not args.no_browser)
    return 0


def cmd_sync(args) -> int:
    os.makedirs(paths.PROJECTS_DIR, exist_ok=True)
    failed = []
    for student in load_roster():
        ref = student.repo
        if not student.github_url:
            has_zip = os.path.isdir(os.path.join(paths.PROJECTS_DIR, uploads.folder_for(student.name)))
            print("- %-40s %s" % (student.name, "uses uploaded zip" if has_zip else "no repository submitted yet"), flush=True)
        elif not ref:
            print("! %s: not a repository URL (%r)" % (student.name, student.github_url), flush=True)
            failed.append(student.name)
        elif not clone_or_update(ref, args.update):
            failed.append(student.name)
    print_summary(write_manifest())
    if failed:
        print("\nProblems with: " + ", ".join(failed))
    return 1 if failed else 0


def cmd_add(args) -> int:
    ref = repos.parse_repo_url(args.url)
    if not ref:
        print("Not a repository URL: %s" % args.url)
        return 2
    students = load_roster()
    student = find_by_repo(students, ref)
    if student is None and args.name:
        student = find_by_name(students, args.name)
        if student is None:
            student = Student(name=public_name(args.name))
            students.append(student)
        student.github_url = ref.web_url
    if student is not None:
        if args.name:
            student.name = public_name(args.name)
        if args.demo:
            student.demo_video = args.demo
        if args.walkthrough:
            student.walkthrough_video = args.walkthrough
        save_roster(students)
        print("Roster: %s -> %s" % (student.name, ref.web_url))
    os.makedirs(paths.PROJECTS_DIR, exist_ok=True)
    ok = clone_or_update(ref, update=True)
    print_summary(write_manifest())
    return 0 if ok else 1


def cmd_import_zip(args) -> int:
    students = load_roster()
    student = find_by_name(students, args.name)
    if student is None and not args.add:
        names = [s.name for s in students]
        close = difflib.get_close_matches(public_name(args.name), names, n=3, cutoff=0.5)
        print("No student named %r in students.csv." % args.name)
        if close:
            print("Did you mean: " + ", ".join(close) + "?")
        print("Use the name exactly as it appears there, or add --add to add a new student.")
        return 2
    if student is None:
        student = Student(name=public_name(args.name))
        students.append(student)
        save_roster(students)
        print("Roster: added %s" % student.name)

    try:
        result = uploads.import_zip(args.zip, student.name, title=args.title or "")
    except (uploads.UploadError, OSError) as err:
        print("Couldn't import %s: %s" % (args.zip, err))
        return 1

    print("%s %s -> projects/%s (%d files, %d Python%s)" % (
        "Replaced" if result.replaced else "Imported", os.path.basename(args.zip), result.folder,
        result.files, result.py_files, ", left out %d cache/system files" % result.dropped if result.dropped else ""))
    if not result.py_files:
        print("! No Python files in the zip; the student may have zipped the wrong folder.")
    if student.repo and os.path.isdir(os.path.join(paths.PROJECTS_DIR, student.repo.folder_name)):
        print("! %s also has a cloned repository; the board shows whichever is newer, so the zip wins until the repository gets newer commits." % student.name)

    print_summary(write_manifest())
    print("\nTo publish it:")
    print("  git add projects/%s" % result.folder)
    print("  git commit -m \"Add %s's project (zip)\"" % student.name)
    print("  git push")
    return 0


def cmd_build(_args) -> int:
    print_summary(write_manifest())
    return 0


# ------------------------------------------------------------------ main -----

def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hub.py", description="Student Projects Test Hub")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("serve", help="start the local web server (default)")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--host", default="127.0.0.1", help="0.0.0.0 lets other computers on your network connect")
    p.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("sync", help="clone every repository in students.csv")
    p.add_argument("--update", action="store_true", help="also git pull projects that are already cloned")
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser("add", help="add a repository (and optionally a student) and clone it")
    p.add_argument("url", help="GitHub URL or owner/repo")
    p.add_argument("--name", help="student's name; saved as first name + last initial (adds/updates the students.csv row)")
    p.add_argument("--demo", help="YouTube link to the demo video")
    p.add_argument("--walkthrough", help="YouTube link to the walkthrough video")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("import-zip", help="add a project a student handed in as a .zip")
    p.add_argument("zip", help="path to the .zip file")
    p.add_argument("--name", required=True, help="student's name: full ('Ada Lovelace') or as in students.csv ('Ada L.')")
    p.add_argument("--title", help="project title shown on the board (default: from the zip's name)")
    p.add_argument("--add", action="store_true", help="add the student to students.csv if they aren't there")
    p.set_defaults(func=cmd_import_zip)

    p = sub.add_parser("build", help="rebuild projects.json and print a summary")
    p.set_defaults(func=cmd_build)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)
    if args.command is None:                       # bare `python hub.py` = serve
        args = parser.parse_args(["serve", *(argv or [])])
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
