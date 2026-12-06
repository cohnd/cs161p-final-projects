"""
project-settings.json - optional per-project overrides, keyed by folder name
in projects/. Every field is optional:

    {
      "OWNER-REPO": {
        "entry": "src/main.py",      file to run (instead of the auto-detected one)
        "title": "Calculator",       display name (students.csv has a title column too)
        "packages": ["numpy"],       extra pip packages to install
        "cwd": "root",               working folder: "entry" (default) or "root"
        "hidden": true               leave it off the project list
      }
    }

Keys starting with "$" are comments.
"""
from __future__ import annotations

import json
import os
import sys

from . import paths

KNOWN_FIELDS = {"entry", "title", "packages", "cwd", "hidden"}


def load_project_settings(path: str = paths.SETTINGS_PATH) -> dict:
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as err:
        print("warning: couldn't read %s: %s" % (os.path.basename(path), err), file=sys.stderr)
        return {}
    settings = {}
    for folder, values in data.items():
        if folder.startswith("$") or not isinstance(values, dict):
            continue
        unknown = set(values) - KNOWN_FIELDS
        if unknown:
            print("warning: %s: unknown setting(s) %s" % (folder, ", ".join(sorted(unknown))), file=sys.stderr)
        settings[folder] = values
    return settings
