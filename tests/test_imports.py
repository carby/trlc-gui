"""The package imports, and its modules keep the import rules.

The rules are the table in docs/gui/component-diagrams.md, section 3, with
the arrows of docs/gui/package-diagrams.md, diagram 2. Every module of the
package must be listed in RULES, so a new module can't slip past them.

Tkinter_GUI is checked here too: only cli and ui import tkinter, no module
imports another standard library user interface (OTHER_UI), and a widget
that ttk has is taken from ttk, never from tkinter (THEMED).

What it can't see:
- It reads import statements, so an import made at run time, with
  importlib or __import__, isn't checked. Nor is a widget class reached
  some other way than tk.Name or "from tkinter import Name", such as
  getattr(tkinter, "Button"). "from tkinter import *" is refused outright.
- "stdlib" allows any standard library module except tkinter and OTHER_UI.
  A module that pulls tkinter in some other way would pass. No model module
  has a reason to import one.
"""

import ast
import shutil
import sys
import tkinter
import tkinter.ttk
from importlib.metadata import version
from pathlib import Path

import trlc_gui

PACKAGE = Path(trlc_gui.__file__).parent

STDLIB = "stdlib"  # any standard library module except tkinter, OTHER_UI

# Standard library modules that build a user interface other than with
# Tkinter and ttk: a terminal UI, turtle graphics, IDLE, and Tix, the
# unthemed widget set that Python 3.13 removed (Tkinter_GUI).
OTHER_UI = {"curses", "turtle", "turtledemo", "idlelib", "tkinter.tix"}

# Widgets that tkinter and ttk both have: the UI takes them from ttk.
# Widgets only tkinter has, such as Text, Tk and Menu, are allowed.
THEMED = {name for name in tkinter.ttk.__all__
          if isinstance(getattr(tkinter, name, None), type)}

VIEWS = {"trlc_gui.ui.record_tree", "trlc_gui.ui.details_pane",
         "trlc_gui.ui.diagnostics_pane", "trlc_gui.ui.search_bar",
         "trlc_gui.ui.banners"}

# The text size and the columns' fit, which App and the views share: no
# view, and it imports only tkinter.
TEXT_SIZE = "trlc_gui.ui.text_size"

# What each module may import, besides its own package's __init__.
RULES = {
    "trlc_gui": {STDLIB},
    # cli creates the BackgroundLoader and the watcher it passes to App;
    # the BackgroundLoader makes its own ProjectLoader.
    "trlc_gui.cli": {STDLIB, "tkinter", "trlc_gui.ui.app",
                     "trlc_gui.model.background", "trlc_gui.model.watcher"},
    "trlc_gui.ui": {STDLIB},
    "trlc_gui.ui.app": {STDLIB, "tkinter", "trlc_gui.model.project",
                        "trlc_gui.model.background",
                        "trlc_gui.model.watcher", TEXT_SIZE} | VIEWS,
    **{view: {STDLIB, "tkinter", "trlc_gui.model.project", TEXT_SIZE}
       for view in VIEWS},
    TEXT_SIZE: {STDLIB, "tkinter"},
    "trlc_gui.model": {STDLIB},
    "trlc_gui.model.background": {STDLIB, "trlc_gui.model.loader",
                                  "trlc_gui.model.project"},
    "trlc_gui.model.loader": {STDLIB, "trlc", "trlc_gui.model.discovery",
                              "trlc_gui.model.project"},
    "trlc_gui.model.watcher": {STDLIB, "trlc_gui.model.discovery"},
    "trlc_gui.model.discovery": {STDLIB},
    "trlc_gui.model.project": {STDLIB},
}

# cli imports the UI and the model only inside a function, after --help
# and --version, which must not load Tkinter or trlc.
LATE = {("trlc_gui.cli", module) for module in (
    "trlc_gui.ui.app", "trlc_gui.model.background",
    "trlc_gui.model.watcher")}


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
                       if f"{base}.{a.name}" in RULES.keys() | OTHER_UI else base
                       for a in node.names]
        else:
            continue
        found += [(target, id(node) in top_level) for target in targets]
    return found


def allowed(importer, target):
    rules = RULES[importer]
    if any(target == ui or target.startswith(ui + ".") for ui in OTHER_UI):
        return False
    if target.startswith("trlc_gui"):
        # Its own package's __init__, or a module it may import.
        return importer.startswith(target + ".") or target in rules
    top = target.split(".")[0]
    if top in ("tkinter", "trlc"):
        return top in rules
    return STDLIB in rules and top in sys.stdlib_module_names


def unthemed_widgets(path):
    """Each widget path takes from tkinter although ttk has it."""
    tree = ast.parse(path.read_text(), str(path))
    # The names import statements bind to the tkinter package itself.
    tk_names = set()
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "tkinter":
                    tk_names.add(alias.asname or "tkinter")
                elif alias.name.startswith("tkinter.") and not alias.asname:
                    tk_names.add("tkinter")
        elif isinstance(node, ast.ImportFrom) and node.module == "tkinter":
            # A star import brings in every widget, unseen by name.
            found += [a.name for a in node.names
                      if a.name in THEMED or a.name == "*"]
    for node in ast.walk(tree):
        if (isinstance(node, ast.Attribute) and node.attr in THEMED
                and isinstance(node.value, ast.Name)
                and node.value.id in tk_names):
            found.append(node.attr)
    return found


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
        broken += [f"{name} uses from tkinter import *" if widget == "*"
                   else f"{name} uses tkinter.{widget}, not ttk.{widget}"
                   for widget in unthemed_widgets(path)]
    return broken


def test_package_imports_with_its_version():
    # lobster-exclude: a smoke test of the package build, not of a requirement
    assert trlc_gui.__version__ == version("trlc-gui")


def test_modules_keep_the_import_rules():
    # lobster-trace: TRLC_GUI.Use_TRLC_API
    # lobster-trace: TRLC_GUI.Tkinter_GUI
    # Among the rules: only trlc_gui.model.loader imports trlc, only cli
    # and ui import tkinter, and the UI takes its widgets from ttk.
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


def test_only_cli_and_ui_may_import_tkinter():
    # lobster-trace: TRLC_GUI.Tkinter_GUI
    may = sorted(name for name, rules in RULES.items() if "tkinter" in rules)
    assert may == sorted(["trlc_gui.cli", "trlc_gui.ui.app", TEXT_SIZE,
                          *VIEWS])


def test_the_ui_package_is_checked():
    # lobster-trace: TRLC_GUI.Tkinter_GUI
    # The rules above only hold for code they see: the ui package must be
    # where the rules expect it.
    assert (PACKAGE / "ui" / "__init__.py").is_file()


def test_themed_widgets_are_the_ones_ttk_has():
    # lobster-trace: TRLC_GUI.Tkinter_GUI
    # Taken from Python's own tkinter.ttk, so a widget ttk gains in a later
    # Python is covered at once.
    assert {"Button", "Entry", "Frame", "Label", "Scrollbar"} <= THEMED
    assert not THEMED & {"Tk", "Toplevel", "Text", "Menu", "Canvas",
                         "Widget"}


def test_rules_catch_a_ui_not_built_with_ttk(tmp_path, monkeypatch):
    # lobster-trace: TRLC_GUI.Tkinter_GUI
    copy = tmp_path / "trlc_gui"
    shutil.copytree(PACKAGE, copy)
    monkeypatch.setattr(sys.modules[__name__], "PACKAGE", copy)
    (copy / "ui" / "banners.py").write_text(
        "import tkinter as tk\n"
        "import tkinter.ttk as ttk\n"
        "from tkinter import Label, Text\n"
        "import curses\n"
        "from tkinter import tix\n"
        "tk.Button(); tk.Text(); ttk.Button(); ttk.Treeview()\n")
    (copy / "ui" / "search_bar.py").write_text(
        "import tkinter\nimport turtle\ntkinter.Entry()\n"
        "from tkinter import *\n")
    (copy / "model" / "project.py").write_text("import idlelib.idle\n")
    assert sorted(broken_rules()) == [
        "trlc_gui.model.project imports idlelib.idle",
        "trlc_gui.ui.banners imports curses",
        "trlc_gui.ui.banners imports tkinter.tix",
        "trlc_gui.ui.banners uses tkinter.Button, not ttk.Button",
        "trlc_gui.ui.banners uses tkinter.Label, not ttk.Label",
        "trlc_gui.ui.search_bar imports turtle",
        "trlc_gui.ui.search_bar uses from tkinter import *",
        "trlc_gui.ui.search_bar uses tkinter.Entry, not ttk.Entry",
    ]
