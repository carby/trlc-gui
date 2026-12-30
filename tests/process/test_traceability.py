"""scripts/traceability.py's pending requirements, and which requirements it
accepts (Requirements_Traceability)."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load_script():
    spec = importlib.util.spec_from_file_location(
        "traceability", ROOT / "scripts/traceability.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def item(path, *names, phrase="Implement and verify"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# An item\n" + "".join(
        f"\n{phrase} `{name}`.\n" for name in names))


def test_pending_requirements_are_those_of_open_items(tmp_path, monkeypatch):
    # lobster-trace: TRLC_GUI_Process.Requirements_Traceability
    script = load_script()
    monkeypatch.setattr(script, "ROOT", tmp_path)
    items = tmp_path / "roadmap/items"
    item(items / "application.md", "TRLC_GUI.Application", "TRLC_GUI.Second")
    item(items / "process.md", "TRLC_GUI_Process.Process")
    item(items / "bare.md", "Bare")
    item(items / "other.md", "Other.Name")
    item(items / "lookalike.md", "TRLC_GUI_Other.Name")
    # Only mentioned, so it still needs its test.
    item(items / "mention.md", "TRLC_GUI.Mentioned", phrase="See also")
    item(tmp_path / "roadmap/archive/closed.md", "TRLC_GUI.Closed")

    assert script.pending_requirements() == {
        "TRLC_GUI.Application", "TRLC_GUI.Second", "TRLC_GUI_Process.Process"}


@pytest.mark.parametrize("tested, justified, pending, problem", [
    (True, False, False, None),
    (False, True, False, None),
    (False, False, True, None),
    (False, False, False, "has no test and no verified_without_test"),
    (True, True, False, "has both tests and verified_without_test"),
    (True, True, True, "has both tests and verified_without_test"),
])
def test_a_requirement_has_a_test_or_a_justification(
        monkeypatch, capsys, tested, justified, pending, problem):
    # lobster-trace: TRLC_GUI_Process.Requirements_Traceability
    # A stand-in for LOBSTER's report, where a justification hides the tests.
    script = load_script()
    requirement = {
        "name": "TRLC_GUI.Name",
        "location": {"file": "requirements/gui.trlc", "line": 5},
        "just_down": ["Demonstration: it is seen."] if justified else [],
        "tracing_status": ("JUSTIFIED" if justified else
                           "OK" if tested else "MISSING")}
    # LOBSTER leaves the list out where there is none.
    if tested:
        requirement["ref_down"] = ["pyunit test_name.test_it:1"]
    monkeypatch.setattr(script, "build_report", lambda: {"levels": [
        {"name": "requirements", "items": [requirement]},
        {"name": "tests", "items": []}]})
    monkeypatch.setattr(script, "pending_requirements",
                        lambda: {"TRLC_GUI.Name"} if pending else set())

    assert script.main() == (1 if problem else 0)
    found = [line for line in capsys.readouterr().out.splitlines()
             if line.startswith("requirements/gui.trlc:5: ")]
    assert len(found) == (1 if problem else 0)
    assert not problem or problem in found[0]
