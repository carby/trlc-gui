"""Static checks that trlc-gui depends on nothing but trlc.

Minimal_Dependencies allows the standard library, the trlc package and the
packages trlc requires. The first test checks what the package declares,
the second what its code imports, so a module imported without being
declared is caught too.
"""

import ast
import re
import sys
from importlib.metadata import packages_distributions, requires
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / "src" / "trlc_gui"


def requirement_name(requirement):
    """The distribution name of a Requires-Dist entry, normalised."""
    name = re.match(r"[A-Za-z0-9._-]+", requirement).group()
    return re.sub(r"[-_.]+", "-", name).lower()


def dependency_closure(distribution):
    """distribution and every distribution it requires, all the way down.

    Markers and extras are ignored, so this can only allow too much, never
    too little.
    """
    found = set()
    todo = [distribution]
    while todo:
        name = todo.pop()
        if name in found:
            continue
        found.add(name)
        todo.extend(requirement_name(r) for r in requires(name) or [])
    return found


def imported_modules():
    """The top-level module of every absolute import in the package."""
    modules = {}
    for path in sorted(SOURCE.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(), str(path))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module]
            else:
                continue
            for name in names:
                modules.setdefault(name.split(".")[0], f"{path}:{node.lineno}")
    return modules


def test_package_declares_only_trlc():
    # lobster-trace: TRLC_GUI.Minimal_Dependencies
    # The installed metadata is the wheel's: uv_build writes both from
    # pyproject.toml.
    declared = {requirement_name(r) for r in requires("trlc-gui") or []}
    assert declared == {"trlc"}


def test_code_imports_only_stdlib_and_trlc():
    # lobster-trace: TRLC_GUI.Minimal_Dependencies
    allowed_distributions = dependency_closure("trlc")
    owners = packages_distributions()

    def allowed(module):
        if module in sys.stdlib_module_names or module == "trlc_gui":
            return True
        return any(requirement_name(d) in allowed_distributions
                   for d in owners.get(module, []))

    stray = {m: where for m, where in imported_modules().items()
             if not allowed(m)}
    assert stray == {}
