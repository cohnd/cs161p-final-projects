"""
Browser-friendly stand-ins for desktop behaviour students' programs rely on.

    input()           waits for the terminal (and lets Stop interrupt it)
    time.sleep()      really pauses, and flushes output first
    os.system("cls")  clears the terminal; other commands are skipped
    open()            tolerates Windows-style paths and file-name case
    plt.show()        sends charts to the Plots tab
    Image.show()      sends PIL images to the Plots tab

To support another desktop behaviour, add a function here and register it in
install() (for builtins) or prepare_libraries() (for third-party packages).
"""
import builtins
import io
import os
import sys
import time

from . import bridge
from .packages import importable

_real_open = builtins.open


# ----------------------------------------------------------- builtins -------

def _input(prompt=""):
    if prompt:
        sys.stdout.write(str(prompt))
    sys.stdout.flush()
    sys.stderr.flush()
    while True:
        line = bridge.read_line(100)      # short waits let Ctrl+C / Stop get through
        if line is not None:
            return line


def _sleep(secs):
    secs = float(secs)
    if secs < 0:
        raise ValueError("sleep length must be non-negative")
    sys.stdout.flush()                    # so "Loading..." animations appear as they would
    end = time.monotonic() + secs
    while True:
        left = end - time.monotonic()
        if left <= 0:
            return
        bridge.wait(min(left, 0.1))


def _system(command):
    cmd = str(command).strip().lower()
    if cmd in ("cls", "clear"):
        sys.stdout.flush()
        bridge.clear_screen()
        return 0
    if cmd.startswith("pause"):
        _input("Press Enter to continue . . . ")
        return 0
    bridge.note("os.system(%r) can't run in the browser; it was skipped." % command)
    return 1


def is_windows_absolute(path):
    return len(path) > 2 and path[1] == ":" and path[2] in "\\/"


def _match_case_insensitive(path, must_exist=True):
    """Find `path` ignoring upper/lower case, as Windows would. None if not found."""
    parts = path.split("/")
    current = "/" if path.startswith("/") else "."
    for part in parts if must_exist else parts[:-1]:
        if part in ("", "."):
            continue
        if part == "..":
            current = os.path.join(current, part)
            continue
        try:
            entries = os.listdir(current)
        except OSError:
            return None
        match = next((e for e in entries if e == part), None) or \
            next((e for e in entries if e.lower() == part.lower()), None)
        if match is None:
            return None
        current = os.path.join(current, match)
    if not must_exist:
        current = os.path.join(current, parts[-1])
    return os.path.normpath(current)


def _open(file, mode="r", *args, **kwargs):
    if isinstance(file, str) and "\\" in file and not is_windows_absolute(file):
        fixed = file.replace("\\", "/")
        bridge.note("Windows-style path %r was opened as %r." % (file, fixed))
        file = fixed
    try:
        return _real_open(file, mode, *args, **kwargs)
    except FileNotFoundError:
        if not isinstance(file, (str, os.PathLike)):
            raise
        path = os.fspath(file)
        if isinstance(path, bytes):
            raise
        reading = not any(ch in str(mode) for ch in "wax")
        alt = _match_case_insensitive(path, must_exist=reading)
        if not alt or alt == os.path.normpath(path):
            raise
        bridge.note("File %r was matched to %r (file names are case-sensitive here)." % (path, alt))
        return _real_open(alt, mode, *args, **kwargs)


def real_open(*args, **kwargs):
    """The unpatched open(), for the hub's own file access."""
    return _real_open(*args, **kwargs)


def install():
    """Patch builtins before the student's program starts."""
    builtins.input = _input
    builtins.open = _open
    time.sleep = _sleep
    os.system = _system


# ------------------------------------------------- third-party packages ----

def _setup_matplotlib():
    import warnings

    import matplotlib
    matplotlib.use("Agg", force=True)
    import matplotlib.pyplot as plt

    # Pyodide's matplotlib build triggers this inside its own text drawing;
    # it isn't caused by the student's code, so don't show it to them.
    warnings.filterwarnings("ignore", message=r"The [xy] parameter as float was deprecated")

    def show(*_args, **_kwargs):
        for num in plt.get_fignums():
            fig = plt.figure(num)
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=110, bbox_inches="tight", facecolor="white")
            bridge.show_image(buf.getvalue(), fig.get_label() or "Figure %d" % num)
        plt.close("all")

    plt.show = show


def _setup_pil():
    from PIL import Image

    def show(self, title=None, **_kwargs):
        img = self if self.mode in ("RGB", "RGBA", "L", "LA", "P", "1") else self.convert("RGBA")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        bridge.show_image(buf.getvalue(), title or "Image")

    Image.Image.show = show


def show_open_figures():
    """Display matplotlib figures that were drawn but never shown (notebook style)."""
    plt = sys.modules.get("matplotlib.pyplot")
    if plt is not None and plt.get_fignums():
        plt.show()


def prepare_libraries(imports):
    """Adapt third-party libraries the project uses. Called once packages are installed."""
    used = set(imports)
    if used & {"matplotlib", "pylab", "seaborn", "pandas"} and importable("matplotlib"):
        bridge.status("Preparing matplotlib")
        _setup_matplotlib()
    if "PIL" in used and importable("PIL"):
        _setup_pil()
