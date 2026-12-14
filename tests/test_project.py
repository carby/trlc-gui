"""Static checks of the project setup.

Python_Project is verified by inspection (docs/test-plan.md, section 5).
These tests repeat the parts of that review a machine can check, so a later
edit to pyproject.toml or .python-version can't quietly undo it.
"""

import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def pyproject():
    with open(ROOT / "pyproject.toml", "rb") as f:
        return tomllib.load(f)


def test_project_targets_python_3_11():
    # lobster-trace: TRLC_GUI.Python_Project
    assert (ROOT / ".python-version").read_text().strip() == "3.11"
    assert pyproject()["project"]["requires-python"] == ">=3.11"
    assert sys.version_info[:2] == (3, 11)


def test_dependencies_are_managed_with_uv():
    # lobster-trace: TRLC_GUI.Python_Project
    # The CI run uses `uv run --locked`, which fails if uv.lock is out of
    # date with pyproject.toml, so its presence is what's left to check.
    assert (ROOT / "uv.lock").is_file()
    assert "uv_build" in pyproject()["build-system"]["build-backend"]
