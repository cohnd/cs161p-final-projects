"""
Command line for the hub:  python hub.py <command>

    serve   start the local web server and open the hub (default command)
    sync    clone every repository listed in students.csv (--update also pulls)
    add     add a student/repository to students.csv and clone it
    build   rebuild projects.json and print a summary of every project

Each command is a small function below; add new ones the same way.
"""
from __future__ import annotations

import argparse
import os
import sys

from . import paths, repos
from .manifest import write_manifest
from .roster import Student, find_by_repo, load_roster, save_roster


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
        else:
            state = "NOT CLONED" if s["repoUrl"] else "no repository yet"
        missing = [label for label, key in (("demo", "demoVideo"), ("walkthrough", "walkthroughVideo")) if not s[key]]
        videos = "missing video: " + ", ".join(missing) if missing else "videos ok"
        print("  %-22s %-36s %s" % (s["name"], state, videos))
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
            print("- %-40s no repository submitted yet" % student.name, flush=True)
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
        student = Student(name=args.name, github_url=ref.web_url)
        students.append(student)
    if student is not None:
        if args.name:
            student.name = args.name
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
    p.add_argument("--name", help="student's name (adds/updates the students.csv row)")
    p.add_argument("--demo", help="YouTube link to the demo video")
    p.add_argument("--walkthrough", help="YouTube link to the walkthrough video")
    p.set_defaults(func=cmd_add)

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
