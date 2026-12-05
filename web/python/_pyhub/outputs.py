"""Spotting files the program created or changed, so the page can offer them."""
import os

from pyodide.ffi import to_js

from .shims import real_open

_snapshot = {}


def _walk(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            yield os.path.relpath(full, root), full, os.stat(full)


def take_snapshot(root):
    """Remember every file's size and modification time."""
    _snapshot.clear()
    for rel, _full, st in _walk(root):
        _snapshot[rel] = (st.st_size, st.st_mtime_ns)


def changed_files(root, max_files=100, max_bytes=5 * 1024 * 1024):
    """[{path, size, new, data?}] for files that differ from the snapshot."""
    changed = []
    for rel, full, st in _walk(root):
        if _snapshot.get(rel) == (st.st_size, st.st_mtime_ns):
            continue
        item = {"path": rel, "size": st.st_size, "new": rel not in _snapshot}
        if st.st_size <= max_bytes:
            with real_open(full, "rb") as f:
                item["data"] = to_js(f.read())
        changed.append(item)
        if len(changed) >= max_files:
            break
    return changed
