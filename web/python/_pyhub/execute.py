"""Running the student's file as __main__ and reporting errors like Python would."""
import ast
import builtins
import linecache
import os
import runpy
import sys
import traceback

from . import bridge, scan, shims


def run_file(project_root, entry, cwd_mode="entry", cols=80, rows=24):
    """Run `entry` (relative to project_root). Returns the exit code."""
    path = os.path.join(project_root, entry)
    entry_dir = os.path.dirname(path)
    os.chdir(project_root if cwd_mode == "root" else entry_dir)
    os.environ["COLUMNS"], os.environ["LINES"] = str(int(cols)), str(int(rows))
    for folder in (project_root, entry_dir):           # entry folder ends up first
        while folder in sys.path:
            sys.path.remove(folder)
        sys.path.insert(0, folder)
    sys.argv = [os.path.basename(entry)]
    shims.install()

    code = 0
    try:
        if entry.endswith(".ipynb"):
            _run_notebook(path)
        else:
            runpy.run_path(path, run_name="__main__")
    except SystemExit as exc:
        code = _exit_code(exc)
    except KeyboardInterrupt:
        sys.stdout.flush()
        print("\nKeyboardInterrupt", file=sys.stderr)
        code = 130
    except BaseException as exc:                         # noqa: BLE001 - report it like Python
        _report(exc, project_root)
        code = 1
    finally:
        _flush()
    return code


def _flush():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except Exception:                                # noqa: BLE001
            pass


def _exit_code(exc):
    if exc.code is None:
        return 0
    if isinstance(exc.code, int):
        return exc.code
    print(exc.code, file=sys.stderr)
    return 1


def _report(exc, project_root):
    """Print the traceback without the hub's own frames, then a hint if we have one."""
    tb = exc.__traceback__
    while tb is not None and not tb.tb_frame.f_code.co_filename.startswith(project_root + "/"):
        tb = tb.tb_next
    sys.stdout.flush()
    traceback.print_exception(type(exc), exc, tb)
    sys.stderr.flush()
    message = _hint_for(exc)
    if message:
        bridge.hint(message)


def _hint_for(exc):
    if isinstance(exc, ModuleNotFoundError) and exc.name:
        top = exc.name.split(".")[0]
        return scan.BROWSER_LIMITS.get(top) or \
            "'%s' isn't available in the browser (no installable package was found)." % top
    if isinstance(exc, FileNotFoundError) and exc.filename:
        name = str(exc.filename)
        if shims.is_windows_absolute(name):
            return "The program uses a Windows path (%s); only the project's own files exist here." % name
        here = ", ".join(sorted(os.listdir("."))[:15]) or "(none)"
        return "Working folder is %s, which contains: %s" % (os.getcwd(), here)
    if isinstance(exc, RuntimeError) and "thread" in str(exc).lower():
        return "Threads can't be started in the browser."
    if isinstance(exc, OSError) and "not supported" in str(exc).lower():
        return "This operation isn't supported inside the browser sandbox."
    return None


def _run_notebook(path):
    """Run a notebook's code cells in order, echoing each cell's last expression."""
    with shims.real_open(path, encoding="utf-8") as f:
        cells = scan.notebook_cells(f.read())
    env = {"__name__": "__main__", "__file__": path, "__builtins__": builtins}
    env["display"] = lambda *objs, **_kw: print(*objs, sep="\n")
    for number, source in enumerate(cells, 1):
        filename = "%s [cell %d]" % (path, number)
        linecache.cache[filename] = (len(source), None, source.splitlines(True), filename)
        tree = ast.parse(source, filename)
        last_expr = None
        if tree.body and isinstance(tree.body[-1], ast.Expr):
            last_expr = ast.Expression(tree.body.pop().value)
        exec(compile(tree, filename, "exec"), env)
        if last_expr is not None:
            value = eval(compile(last_expr, filename, "eval"), env)
            if value is not None:
                print(repr(value))
        shims.show_open_figures()
