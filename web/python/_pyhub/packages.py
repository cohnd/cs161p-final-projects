"""
Working out and installing the packages a project needs.

Two sources, tried in order:
  1. Pyodide's own package set (numpy, pandas, matplotlib, ...). The worker
     loads these with pyodide.loadPackagesFromImports, using plan()["missing"].
  2. PyPI, through micropip, for whatever is still missing afterwards
     (pure-Python packages only - that's a browser limitation).
"""
import importlib
import importlib.metadata
import importlib.util

from . import bridge, scan


def importable(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError, AttributeError):
        return False


def _installed(dist_name):
    try:
        importlib.metadata.distribution(dist_name)
        return True
    except importlib.metadata.PackageNotFoundError:
        return False


def _short(err):
    lines = str(err).strip().splitlines()
    text = lines[0] if lines else type(err).__name__
    return text if len(text) <= 200 else text[:197] + "..."


def plan(project, extra_packages=()):
    """Decide what to install. `project` is a scan.scan_project() result."""
    return {
        "missing": [m for m in project["allImports"] if not importable(m)],
        "imports": project["imports"],
        "requirements": project["requirements"],
        "extra": [str(p) for p in extra_packages],
        "warnings": project["warnings"],
    }


def _pypi_specs(plan):
    """Requirement strings to hand to micropip, each with the reason it's needed."""
    specs, seen = [], set()

    def want(spec, reason):
        key = scan.normalize(scan.requirement_name(spec))
        if key not in seen:
            seen.add(key)
            specs.append((spec, reason))

    for module in plan["missing"]:
        if module not in scan.STDLIB and not importable(module):
            want(scan.PYPI_NAMES.get(module, module), "import " + module)

    for spec in list(plan["requirements"]) + list(plan["extra"]):
        name = scan.requirement_name(spec)
        alias = scan.REQUIREMENT_ALIASES.get(scan.normalize(name))
        if alias:
            spec = name = alias
        if name in scan.STDLIB or name.lower() in scan.STDLIB:
            continue                                     # e.g. "random" listed in requirements.txt
        if _installed(name) or importable(name):
            continue
        want(spec, "requirements.txt" if spec in plan["requirements"] else "project settings")
    return specs


async def install(plan):
    """Install from PyPI what Pyodide's package set didn't cover. Never raises."""
    importlib.invalidate_caches()
    specs = _pypi_specs(plan)
    installed, failed = [], []
    if not specs:
        return {"installed": installed, "failed": failed}

    import pyodide_js
    bridge.status("Installing from PyPI: " + ", ".join(spec for spec, _ in specs))
    await pyodide_js.loadPackage("micropip")
    import micropip

    for spec, reason in specs:
        try:
            await micropip.install(spec)
            installed.append(spec)
            continue
        except Exception as err:                        # noqa: BLE001 - report and carry on
            error = err
        bare = scan.requirement_name(spec)
        if bare != spec:                                 # a pinned version may not exist for the browser
            try:
                await micropip.install(bare)
                installed.append(bare + " (version pin ignored)")
                continue
            except Exception as err:                    # noqa: BLE001
                error = err
        failed.append({"name": spec, "reason": reason, "error": _short(error)})

    importlib.invalidate_caches()
    return {"installed": installed, "failed": failed}
