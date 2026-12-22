"""scripts/traceability.py's pending requirements
(Requirements_Traceability)."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_script():
    spec = importlib.util.spec_from_file_location(
        "traceability", ROOT / "scripts/traceability.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def item(path, name):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# An item\n\nImplement and verify `{name}`.\n")


def test_pending_requirements_are_those_of_open_items(tmp_path, monkeypatch):
    # lobster-trace: TRLC_GUI_Process.Requirements_Traceability
    script = load_script()
    monkeypatch.setattr(script, "ROOT", tmp_path)
    items = tmp_path / "roadmap/items"
    item(items / "application.md", "TRLC_GUI.Application")
    item(items / "process.md", "TRLC_GUI_Process.Process")
    item(items / "bare.md", "Bare")
    item(items / "other.md", "Other.Name")
    item(items / "lookalike.md", "TRLC_GUI_Other.Name")
    item(tmp_path / "roadmap/archive/closed.md", "TRLC_GUI.Closed")

    assert script.pending_requirements() == {
        "TRLC_GUI.Application", "TRLC_GUI_Process.Process"}
