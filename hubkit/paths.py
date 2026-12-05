"""Locations of the hub's files and folders (all absolute)."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PROJECTS_DIR = os.path.join(ROOT, "projects")                 # one folder per cloned repository
MANIFEST_PATH = os.path.join(ROOT, "projects.json")           # generated; read by the web pages
ROSTER_PATH = os.path.join(ROOT, "students.csv")              # students and their links
SETTINGS_PATH = os.path.join(ROOT, "project-settings.json")   # optional per-project overrides
BROWSER_PYTHON_DIR = os.path.join(ROOT, "web", "python")      # Python that runs inside the browser
