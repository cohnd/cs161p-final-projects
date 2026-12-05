"""
Python modules shared with the in-browser runtime.

The project scanner lives in web/python/_pyhub/scan.py because the browser
loads it too; this makes it importable here as `hubkit.shared.scan`, so there
is exactly one copy of the scanning rules.
"""
import sys

from . import paths

if paths.BROWSER_PYTHON_DIR not in sys.path:
    sys.path.insert(0, paths.BROWSER_PYTHON_DIR)

from _pyhub import scan  # noqa: E402  (needs the path above)

__all__ = ["scan"]
