"""
The Python side of the worker protocol - the only module py-worker.js calls.

Prepare phase (once per worker):
    plan(extra_packages)   -> what needs installing      (worker then loads Pyodide packages)
    await install(plan)    -> installs the rest from PyPI, adapts libraries, snapshots files
Run phase:
    run(entry, cwd_mode, cols, rows) -> exit code
    changed_files()        -> files the program wrote
    take_snapshot()        -> call again after re-copying project files
"""
import sys

from . import execute, outputs, packages, scan, shims

PROJECT_ROOT = "/project"           # where the worker copies the project's files
sys.dont_write_bytecode = True      # keep __pycache__ out of the output files

_project = None


def plan(extra_packages=()):
    global _project
    _project = scan.scan_project(PROJECT_ROOT)
    return packages.plan(_project, extra_packages)


async def install(the_plan):
    result = await packages.install(the_plan)
    shims.prepare_libraries(the_plan["imports"])
    take_snapshot()
    return result


def take_snapshot():
    outputs.take_snapshot(PROJECT_ROOT)


def run(entry, cwd_mode="entry", cols=80, rows=24):
    return execute.run_file(PROJECT_ROOT, entry, cwd_mode, cols, rows)


def changed_files():
    return outputs.changed_files(PROJECT_ROOT)
