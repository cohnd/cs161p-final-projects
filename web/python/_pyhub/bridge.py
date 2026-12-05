"""
Calls from Python into the JavaScript worker.

py-worker.js registers a JS module named `_pyhub_bridge`; this wraps it in
plain Python functions so the rest of _pyhub never touches JS values directly.
"""
import _pyhub_bridge as _js
from pyodide.ffi import to_js

_notes_sent = set()


def status(text, level="info"):
    """Progress message shown while the project is being prepared."""
    _js.status(str(text), level)


def note(text):
    """Something the hub did on the program's behalf (shown once per run)."""
    text = str(text)
    if text not in _notes_sent:
        _notes_sent.add(text)
        _js.note(text)


def hint(text):
    """Advice printed under an error message."""
    _js.hint(str(text))


def clear_screen():
    _js.clear()


def show_image(png_bytes, title):
    _js.image(to_js(png_bytes), str(title))


def read_line(timeout_ms):
    """A line typed by the user, or None if none arrived in time. EOFError at end of input."""
    line = _js.read_line(timeout_ms)
    if line is None:
        return None
    if line is False:
        raise EOFError("EOF when reading a line")
    return str(line)


def wait(seconds):
    """Block (without busy-waiting) for up to `seconds`; returns early on Stop."""
    _js.sleep(float(seconds))
