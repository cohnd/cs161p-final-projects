"""
_pyhub.scan - inspects a project folder and works out:

  * which files to load into the browser,
  * which .py (or .ipynb) file is most likely the program's entry point,
  * which modules it imports and which packages requirements.txt lists,
  * features that cannot work inside a browser (tkinter, threads, ...).

Used in two places, so there is one set of rules:
  * desktop: hubkit.manifest builds projects.json with it (Python 3.8+)
  * browser: _pyhub.runtime decides what to install with it (Pyodide)
Standard library only.
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys

# --------------------------------------------------------------------------
# What to load
# --------------------------------------------------------------------------

SKIP_DIRS = {
    ".git", ".hg", ".svn", ".github", "__pycache__", ".venv", "venv", "env",
    "virtualenv", "node_modules", ".idea", ".vscode", ".vs", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".tox", ".ipynb_checkpoints", "__MACOSX",
    "site-packages",
}
UPLOAD_INFO_FILE = ".hub-upload.json"   # written by hubkit/uploads.py into projects handed in as a zip
SKIP_FILE_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini", UPLOAD_INFO_FILE}
SKIP_FILE_EXTS = {
    ".pyc", ".pyo", ".pyd", ".exe", ".dll", ".so", ".dylib", ".class", ".o",
    ".obj", ".lib", ".msi",
}
MAX_FILE_BYTES = 20 * 1024 * 1024      # single file
MAX_TOTAL_BYTES = 150 * 1024 * 1024    # whole project
MAX_SOURCE_BYTES = 2 * 1024 * 1024     # .py/.ipynb files we parse

# --------------------------------------------------------------------------
# Package knowledge
# --------------------------------------------------------------------------

# import name -> PyPI name, where they differ
PYPI_NAMES = {
    "bs4": "beautifulsoup4", "PIL": "pillow", "sklearn": "scikit-learn",
    "skimage": "scikit-image", "yaml": "pyyaml", "cv2": "opencv-python",
    "dateutil": "python-dateutil", "dotenv": "python-dotenv",
    "docx": "python-docx", "pptx": "python-pptx", "Crypto": "pycryptodome",
    "attr": "attrs", "serial": "pyserial", "jwt": "pyjwt", "git": "gitpython",
    "discord": "discord.py", "telegram": "python-telegram-bot",
    "fitz": "pymupdf", "magic": "python-magic", "OpenGL": "pyopengl",
    "pygame": "pygame-ce", "wx": "wxpython", "gi": "pygobject",
    "usb": "pyusb", "mpl_toolkits": "matplotlib", "pylab": "matplotlib",
    "speech_recognition": "SpeechRecognition", "Levenshtein": "levenshtein",
    "google": "protobuf", "googleapiclient": "google-api-python-client",
    "nacl": "pynacl", "zmq": "pyzmq", "win32api": "pywin32",
    "win32con": "pywin32", "pyfiglet": "pyfiglet", "art": "art",
}

# requirement name -> what to install instead (normalised names)
REQUIREMENT_ALIASES = {"pygame": "pygame-ce", "sklearn": "scikit-learn"}

# Things that cannot work in a browser tab. top-level import -> explanation
BROWSER_LIMITS = {
    "tkinter": "tkinter opens desktop windows; GUI programs can't run in the browser.",
    "customtkinter": "customtkinter opens desktop windows; GUI programs can't run in the browser.",
    "turtle": "turtle graphics needs tkinter, which isn't available in the browser.",
    "pygame": "pygame needs a desktop window; the browser runner has no display for it.",
    "pyglet": "pyglet needs a desktop window.",
    "arcade": "arcade needs a desktop window.",
    "kivy": "kivy needs a desktop window.",
    "PyQt5": "Qt desktop GUIs can't run in the browser.",
    "PyQt6": "Qt desktop GUIs can't run in the browser.",
    "PySide2": "Qt desktop GUIs can't run in the browser.",
    "PySide6": "Qt desktop GUIs can't run in the browser.",
    "wx": "wxPython desktop GUIs can't run in the browser.",
    "curses": "curses full-screen terminal apps aren't supported in the browser.",
    "threading": "Threads can't be started in the browser (Thread.start() raises an error).",
    "multiprocessing": "Extra processes can't be started in the browser.",
    "concurrent": "Thread/process pools can't run in the browser.",
    "subprocess": "Other programs can't be launched from the browser.",
    "socket": "Raw network sockets aren't available in the browser.",
    "msvcrt": "msvcrt is Windows-only and isn't available.",
    "winsound": "winsound is Windows-only and isn't available.",
    "win32api": "pywin32 is Windows-only and isn't available.",
    "keyboard": "Reading the keyboard directly isn't possible in the browser.",
    "pynput": "Reading the keyboard/mouse directly isn't possible in the browser.",
    "pyautogui": "Controlling the mouse/keyboard isn't possible in the browser.",
    "playsound": "Playing sounds isn't supported by the browser runner.",
    "pyttsx3": "Text-to-speech engines aren't available in the browser.",
    "requests": "Web requests only work for sites that allow cross-origin (CORS) access.",
}

# Web servers: they run, but a browser tab has no port to serve pages on.
_WEB_SERVER = "%s is a web server; running it shows no page. See the demo video or read the code."
BROWSER_LIMITS.update({name: _WEB_SERVER % name for name in
                       ("fastapi", "flask", "django", "streamlit", "gradio", "dash", "bottle", "tornado", "uvicorn")})

# Removed from the standard library in 3.12/3.13 but still "stdlib" to old code
REMOVED_STDLIB = {
    "imp", "distutils", "asynchat", "asyncore", "smtpd", "cgi", "cgitb",
    "crypt", "telnetlib", "nntplib", "pipes", "sndhdr", "imghdr", "audioop",
    "chunk", "aifc", "sunau", "uu", "xdrlib", "mailcap", "msilib", "nis",
    "ossaudiodev", "spwd", "lib2to3",
}

_FALLBACK_STDLIB = {
    "abc", "argparse", "array", "ast", "asyncio", "base64", "bisect",
    "builtins", "calendar", "collections", "contextlib", "copy", "csv",
    "ctypes", "curses", "dataclasses", "datetime", "decimal", "difflib",
    "enum", "errno", "fractions", "functools", "gc", "getpass", "glob",
    "hashlib", "heapq", "html", "http", "importlib", "inspect", "io",
    "itertools", "json", "logging", "math", "msvcrt", "multiprocessing",
    "operator", "os", "pathlib", "pickle", "platform", "pprint", "queue",
    "random", "re", "secrets", "shutil", "signal", "socket", "sqlite3",
    "statistics", "string", "struct", "subprocess", "sys", "tempfile",
    "textwrap", "threading", "time", "timeit", "tkinter", "traceback",
    "turtle", "typing", "unittest", "urllib", "uuid", "warnings", "weakref",
    "winsound", "xml", "zipfile", "zoneinfo",
}

STDLIB = (
    set(getattr(sys, "stdlib_module_names", _FALLBACK_STDLIB))
    | set(sys.builtin_module_names)
    | REMOVED_STDLIB
    | {"__future__", "__main__"}
)

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def normalize(name: str) -> str:
    """PEP 503 normalisation: 'Python_Dateutil' -> 'python-dateutil'."""
    return re.sub(r"[-_.]+", "-", name).lower()


def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def list_files(root: str):
    """Return (files, skipped): files is [(relpath, size)], posix-style paths."""
    files, skipped, total = [], [], 0
    for dirpath, dirnames, filenames in os.walk(root):
        keep = []
        for d in sorted(dirnames):
            full = os.path.join(dirpath, d)
            if d in SKIP_DIRS or os.path.exists(os.path.join(full, "pyvenv.cfg")):
                continue
            keep.append(d)
        dirnames[:] = keep
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            ext = os.path.splitext(name)[1].lower()
            if name in SKIP_FILE_NAMES or ext in SKIP_FILE_EXTS:
                continue
            try:
                size = os.path.getsize(full)
            except OSError:
                continue
            if size > MAX_FILE_BYTES:
                skipped.append((rel, "larger than %d MB" % (MAX_FILE_BYTES // 2**20)))
                continue
            if total + size > MAX_TOTAL_BYTES:
                skipped.append((rel, "project size limit reached"))
                continue
            total += size
            files.append((rel, size))
    return files, skipped


def notebook_cells(text: str):
    """Code cells of a .ipynb file, with IPython magics turned into `pass`."""
    try:
        nb = json.loads(text)
    except ValueError:
        return []
    cells = []
    for cell in nb.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        src = cell.get("source", "")
        if isinstance(src, list):
            src = "".join(src)
        lines = []
        for line in src.splitlines():
            stripped = line.lstrip()
            if stripped.startswith(("%", "!")):
                line = line[: len(line) - len(stripped)] + "pass  # " + stripped
            lines.append(line)
        cells.append("\n".join(lines))
    return cells


def notebook_source(text: str) -> str:
    return "\n\n".join(notebook_cells(text))


_IMPORT_RE = re.compile(
    r"^[ \t]*(?:from[ \t]+([A-Za-z_]\w*)[\w.]*[ \t]+import\b|import[ \t]+([^#\n;]+))",
    re.M,
)


def imports_in_source(src: str) -> set:
    """Top-level names of absolute imports (also __import__('x') and import_module('x'))."""
    names = set()
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        # newer syntax than this Python understands, or broken code: use a regex
        for m in _IMPORT_RE.finditer(src):
            if m.group(1):
                names.add(m.group(1))
            else:
                for part in m.group(2).split(","):
                    part = part.strip().split(" ")[0]
                    if part:
                        names.add(part.split(".")[0])
        return {n for n in names if n.isidentifier()}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                names.add(node.module.split(".")[0])
        elif isinstance(node, ast.Call) and node.args:
            fn = node.func
            fname = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else ""
            arg = node.args[0]
            if fname in ("__import__", "import_module") and isinstance(arg, ast.Constant) \
                    and isinstance(arg.value, str) and not arg.value.startswith("."):
                names.add(arg.value.split(".")[0])
    return names


_MAIN_GUARD = re.compile(r"""^\s*if\s+__name__\s*==\s*['"]__main__['"]\s*:""", re.M)
_TEST_FILE = re.compile(r"(^test_.*|.*_test|^tests?|^conftest|^setup)\.py$", re.I)

ENTRY_NAME_SCORES = {
    "main.py": 100, "__main__.py": 70, "app.py": 60, "run.py": 60,
    "game.py": 50, "start.py": 50, "play.py": 45, "program.py": 40,
    "project.py": 40, "final.py": 40, "finalproject.py": 40,
    "final_project.py": 40, "menu.py": 30,
}


def rank_entries(sources: dict, local_imports: set) -> list:
    """Order .py/.ipynb files from most to least likely entry point."""
    has_py = any(p.endswith(".py") for p in sources)
    scored = []
    for rel, src in sources.items():
        name = rel.rsplit("/", 1)[-1]
        stem = name.rsplit(".", 1)[0]
        depth = rel.count("/")
        score = ENTRY_NAME_SCORES.get(name.lower(), 0)
        if _MAIN_GUARD.search(src):
            score += 40
        if "input(" in src:
            score += 5
        if stem in local_imports:
            score -= 40          # something else imports it: it's a module
        if _TEST_FILE.match(name):
            score -= 200
        if rel.endswith(".ipynb") and has_py:
            score -= 30
        score -= 15 * depth
        score += min(src.count("\n"), 500) / 100.0
        scored.append((-score, depth, rel.lower(), rel))
    scored.sort()
    return [s[3] for s in scored]


_PLACEHOLDER = re.compile(r"\bTODO\b|coming soon|not (?:yet )?implemented|work in progress|\bWIP\b", re.I)
_BRANCHES = (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.AsyncFor, ast.AsyncWith)


def code_stats(src: str) -> dict:
    """How much a source file actually does: used to spot placeholder projects.

    statements    executable statements, not counting docstrings, imports or the
                  `if __name__ == "__main__":` line
    branches      if/for/while/try blocks (the main guard doesn't count)
    functions     def/class definitions
    inputs        calls to input()
    placeholders  TODO, "coming soon", "not implemented", "work in progress"
    """
    stats = {"statements": 0, "branches": 0, "functions": 0, "inputs": 0,
             "placeholders": len(_PLACEHOLDER.findall(src))}
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        lines = [l.strip() for l in src.splitlines()]
        code = [l for l in lines if l and not l.startswith("#")]
        stats["statements"] = len(code)
        stats["branches"] = sum(1 for l in code if re.match(r"(if|for|while|try)\b", l))
        stats["inputs"] = src.count("input(")
        return stats
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "input":
            stats["inputs"] += 1
        if not isinstance(node, ast.stmt):
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            continue                                    # docstring or bare string
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if isinstance(node, ast.If) and _MAIN_GUARD.match(ast.get_source_segment(src, node) or ""):
            continue
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            stats["functions"] += 1
        elif isinstance(node, _BRANCHES):
            stats["branches"] += 1
        stats["statements"] += 1
    return stats


def project_code_stats(sources: dict) -> dict:
    """code_stats summed over the project's files (test files left out)."""
    total = {"statements": 0, "branches": 0, "functions": 0, "inputs": 0, "placeholders": 0}
    for rel, src in sources.items():
        if _TEST_FILE.match(rel.rsplit("/", 1)[-1]):
            continue
        for key, value in code_stats(src).items():
            total[key] += value
    return total


def parse_requirements(text: str) -> list:
    reqs = []
    for line in text.splitlines():
        line = re.split(r"(^|\s)#", line, maxsplit=1)[0].strip()
        if not line or line.startswith("-") or "://" in line or line.startswith((".", "/")):
            continue
        line = line.split(";")[0].strip()       # drop environment markers
        if line:
            reqs.append(line)
    return reqs


def requirement_name(spec: str) -> str:
    m = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", spec)
    return m.group(1) if m else spec.strip()


def find_readme(files) -> str | None:
    """The README: README*, else a Markdown file with 'readme' in its name (PROJECTREADME.md),
    else any Markdown file (a student's 'Final Project.md'). Shallowest folder wins."""
    def rank(rel):
        name = rel.rsplit("/", 1)[-1].lower()
        if name.startswith("readme"):
            return 0
        if name.endswith((".md", ".markdown")):
            return 1 if "readme" in name else 2
        return None

    ranked = [(r, rel.count("/"), rel) for rel, _size in files if (r := rank(rel)) is not None]
    return min(ranked)[2] if ranked else None


def readme_summary(text: str, limit: int = 220) -> str:
    """First real paragraph of a README, as plain-ish text."""
    paras, cur = [], []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            if cur:
                paras.append(" ".join(cur))
                cur = []
            continue
        if s.startswith(("#", "!", "<", "```", "---", "===", "|")):
            if cur:
                paras.append(" ".join(cur))
                cur = []
            continue
        cur.append(s)
    if cur:
        paras.append(" ".join(cur))
    for p in paras:
        p = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", p)   # [text](link) -> text
        p = re.sub(r"[*_`]+", "", p).strip()
        if len(p) > 20:
            return p if len(p) <= limit else p[: limit - 1].rstrip() + "…"
    return ""


# --------------------------------------------------------------------------
# Main entry
# --------------------------------------------------------------------------


def scan_project(root: str) -> dict:
    files, skipped = list_files(root)

    sources = {}
    for rel, size in files:
        if size > MAX_SOURCE_BYTES:
            continue
        if rel.endswith(".py"):
            sources[rel] = read_text(os.path.join(root, rel))
        elif rel.endswith(".ipynb"):
            sources[rel] = notebook_source(read_text(os.path.join(root, rel)))

    # names that resolve to the project's own modules/packages
    local = set()
    for rel, _size in files:
        parts = rel.split("/")
        for d in parts[:-1]:
            local.add(d)
        if rel.endswith(".py"):
            local.add(parts[-1][:-3])

    all_imports = set()
    for src in sources.values():
        all_imports |= imports_in_source(src)
    external = sorted(n for n in all_imports if n not in local)
    third_party = [n for n in external if n not in STDLIB]

    requirements = []
    req_files = sorted(
        (rel for rel, _ in files if rel.rsplit("/", 1)[-1].lower() == "requirements.txt"),
        key=lambda r: r.count("/"),
    )
    if req_files:
        requirements = parse_requirements(read_text(os.path.join(root, req_files[0])))

    warnings = [
        {"module": n, "message": BROWSER_LIMITS[n]}
        for n in external if n in BROWSER_LIMITS
    ]
    for n in external:
        if n in REMOVED_STDLIB:
            warnings.append({"module": n, "message": "'%s' was removed from newer Python versions." % n})

    imported_locals = set()
    for src in sources.values():
        imported_locals |= imports_in_source(src) & local
    entries = rank_entries(sources, imported_locals)

    readme = find_readme(files)
    summary = ""
    if readme:
        try:
            summary = readme_summary(read_text(os.path.join(root, readme)))
        except OSError:
            pass

    return {
        "files": [{"path": rel, "size": size} for rel, size in files],
        "skipped": [{"path": rel, "reason": why} for rel, why in skipped],
        "entry": entries[0] if entries else None,
        "entries": entries,
        "pyFiles": sum(1 for p in sources if p.endswith(".py")),
        "imports": third_party,
        "allImports": external,
        "requirements": requirements,
        "requirementsFile": req_files[0] if req_files else None,
        "warnings": warnings,
        "usesInput": any("input(" in s for s in sources.values()),
        "codeStats": project_code_stats(sources),
        "readme": readme,
        "summary": summary,
        "totalBytes": sum(size for _rel, size in files),
    }


if __name__ == "__main__":
    print(json.dumps(scan_project(sys.argv[1] if len(sys.argv) > 1 else "."), indent=2))
