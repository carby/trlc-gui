"""The package imports, and its modules keep the import rules.

The rules are the table in docs/gui/component-diagrams.md, section 3, with
the arrows of docs/gui/package-diagrams.md, diagram 2. Every module of the
package must be listed in RULES, so a new module can't slip past them.

What it can't see:
- It reads import statements, so an import made at run time, with
  importlib or __import__, isn't checked.
- "stdlib" allows any standard library module except tkinter itself, so a
  module that pulls tkinter in, such as turtle or idlelib, would pass. No
  model module has a reason to import those.
"""

import ast
import shutil
import sys
from importlib.metadata import version
from pathlib import Path

import trlc_gui

PACKAGE = Path(trlc_gui.__file__).parent

STDLIB = "stdlib"  # any standard library module except tkinter

VIEWS = {"trlc_gui.ui.record_tree", "trlc_gui.ui.details_pane",
         "trlc_gui.ui.diagnostics_pane", "trlc_gui.ui.search_bar",
         "trlc_gui.ui.banners"}

# What each module may import, besides its own package's __init__.
RULES = {
    "trlc_gui": {STDLIB},
    "trlc_gui.cli": {STDLIB, "tkinter", "trlc_gui.ui.app"},
    "trlc_gui.ui": {STDLIB},
    "trlc_gui.ui.app": {STDLIB, "tkinter", "trlc_gui.model.project",
                        "trlc_gui.model.background",
                        "trlc_gui.model.watcher"} | VIEWS,
    **{view: {STDLIB, "tkinter", "trlc_gui.model.project"}
       for view in VIEWS},
    "trlc_gui.model": {STDLIB},
    "trlc_gui.model.background": {STDLIB, "trlc_gui.model.loader",
                                  "trlc_gui.model.project"},
    "trlc_gui.model.loader": {STDLIB, "trlc", "trlc_gui.model.discovery",
                              "trlc_gui.model.project"},
    "trlc_gui.model.watcher": {STDLIB, "trlc_gui.model.discovery"},
    "trlc_gui.model.discovery": {STDLIB},
    "trlc_gui.model.project": {STDLIB},
}

# cli imports ui only inside a function, after --help and --version.
LATE = {("trlc_gui.cli", "trlc_gui.ui.app")}


def module_name(path):
    parts = path.relative_to(PACKAGE.parent).with_suffix("").parts
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def imports(path, name):
    """(imported module, at module level?) for each import in path."""
    tree = ast.parse(path.read_text(), str(path))
    top_level = set(map(id, tree.body))
    package = name if path.name == "__init__.py" else name.rpartition(".")[0]
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            targets = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parent = package.rsplit(".", node.level - 1)[0]
                base = f"{parent}.{base}" if base else parent
            # from package import module imports the module.
            targets = [f"{base}.{a.name}"
                       if f"{base}.{a.name}" in RULES else base
                       for a in node.names]
        else:
            continue
        found += [(target, id(node) in top_level) for target in targets]
    return found


def allowed(importer, target):
    rules = RULES[importer]
    if target.startswith("trlc_gui"):
        # Its own package's __init__, or a module it may import.
        return importer.startswith(target + ".") or target in rules
    top = target.split(".")[0]
    if top in ("tkinter", "trlc"):
        return top in rules
    return STDLIB in rules and top in sys.stdlib_module_names


def broken_rules():
    broken = []
    for path in sorted(PACKAGE.rglob("*.py")):
        name = module_name(path)
        if name not in RULES:
            broken.append(f"{name}: not in the import rules")
            continue
        for target, top_level in imports(path, name):
            if not allowed(name, target):
                broken.append(f"{name} imports {target}")
            elif top_level and (name, target) in LATE:
                broken.append(f"{name} imports {target} at module level")
    return broken


def test_package_imports_with_its_version():
    # lobster-exclude: a smoke test of the package build, not of a requirement
    assert trlc_gui.__version__ == version("trlc-gui")


def test_modules_keep_the_import_rules():
    # lobster-trace: TRLC_GUI.Use_TRLC_API
    # Among the rules: only trlc_gui.model.loader imports trlc.
    assert broken_rules() == []


def test_only_the_loader_may_import_trlc():
    # lobster-trace: TRLC_GUI.Use_TRLC_API
    may = sorted(name for name, rules in RULES.items() if "trlc" in rules)
    assert may == ["trlc_gui.model.loader"]


def test_rules_catch_a_broken_import(tmp_path, monkeypatch):
    # lobster-trace: TRLC_GUI.Use_TRLC_API
    # A copy of the package, with imports that break each kind of rule.
    copy = tmp_path / "trlc_gui"
    shutil.copytree(PACKAGE, copy)
    monkeypatch.setattr(sys.modules[__name__], "PACKAGE", copy)
    (copy / "model" / "project.py").write_text(
        "import trlc\nimport tkinter\n"
        "from trlc_gui.model import loader\n"
        "from . import discovery\n")
    (copy / "model" / "extra.py").write_text("")
    (copy / "cli.py").write_text("from trlc_gui.ui import app\n")
    assert sorted(broken_rules()) == [
        "trlc_gui.cli imports trlc_gui.ui.app at module level",
        "trlc_gui.model.extra: not in the import rules",
        "trlc_gui.model.project imports tkinter",
        "trlc_gui.model.project imports trlc",
        "trlc_gui.model.project imports trlc_gui.model.discovery",
        "trlc_gui.model.project imports trlc_gui.model.loader",
    ]
