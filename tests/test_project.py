"""Static checks of the project setup.

Python_Project and Python_With_Tk are verified by inspection
(docs/test-plan.md, section 5). These tests repeat the parts of that review a
machine can check, so a later edit to pyproject.toml or .python-version can't
quietly undo it.
"""

import shutil
import subprocess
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


def test_uv_uses_only_its_own_python_builds():
    # lobster-trace: TRLC_GUI.Python_With_Tk
    # Without this, uv may pick a system Python, which on Debian and Ubuntu
    # lacks Tkinter unless python3-tk is installed.
    assert pyproject()["tool"]["uv"]["python-preference"] == "only-managed"


def test_tests_run_on_a_uv_managed_python_with_tk():
    # lobster-trace: TRLC_GUI.Python_With_Tk
    # The setting above only matters if uv applies it: the interpreter
    # running the tests (uv run, as the CI run does) must be one of uv's own
    # Python installations, and it must have Tkinter.
    uv = shutil.which("uv")
    assert uv, "uv is not on the PATH"
    managed = Path(subprocess.run(
        [uv, "python", "dir"], check=True, capture_output=True, text=True,
    ).stdout.strip()).resolve()
    assert Path(sys.base_prefix).resolve().is_relative_to(managed)

    import tkinter
    assert tkinter.TkVersion >= 8.6
