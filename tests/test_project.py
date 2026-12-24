"""Static checks of the project setup.

Python_Project and Python_With_Tk are verified by inspection
(docs/test-plan.md, section 5), with these tests repeating the parts of that
review a machine can check, so a later edit to pyproject.toml or
.python-version can't quietly undo it.
"""

import json
import subprocess
import sys
import tomllib
from pathlib import Path

from conftest import expected_python

ROOT = Path(__file__).resolve().parent.parent


def pyproject():
    with open(ROOT / "pyproject.toml", "rb") as f:
        return tomllib.load(f)


def test_project_supports_python_3_11_to_3_14():
    # lobster-trace: TRLC_GUI.Python_Project
    assert pyproject()["project"]["requires-python"] == ">=3.11"
    assert (3, 11) <= sys.version_info[:2] <= (3, 14)


def test_dependencies_are_managed_with_uv():
    # lobster-trace: TRLC_GUI.Python_Project
    # The CI run uses `uv run --locked`, which fails if uv.lock is out of
    # date with pyproject.toml, so its presence is what's left to check.
    assert (ROOT / "uv.lock").is_file()
    assert "uv_build" in pyproject()["build-system"]["build-backend"]


def test_uv_makes_the_environment_on_its_own_python_3_13():
    # lobster-trace: TRLC_GUI.Python_With_Tk
    version = (ROOT / ".python-version").read_text().strip()
    assert version == "3.13"
    uv = pyproject()["tool"]["uv"]
    assert uv["python-preference"] == "only-managed"
    assert uv["required-version"] == ">=0.14.0"


def test_tests_run_on_the_expected_python():
    # lobster-trace: TRLC_GUI.Python_With_Tk
    # lobster-trace: TRLC_GUI.Python_Project
    # The settings above only matter if uv applies them: the interpreter
    # running the tests (uv run, as the CI run does) must be a virtual
    # environment of the Python .python-version names, or that Python itself.
    # With scripts/check --python, the same holds of the Python it names.
    ask = "import json, sys; print(json.dumps([sys.base_prefix, sys.version]))"
    prefix, version = json.loads(subprocess.run(
        [expected_python(), "-I", "-c", ask],
        check=True, capture_output=True, text=True,
    ).stdout)
    # The prefix is what tells that Python from another build of the same
    # version.
    assert sys.base_prefix == prefix
    assert sys.version == version


def test_the_expected_python_is_the_one_scripts_check_names(
        tmp_path, monkeypatch):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # Over .python-version, which isn't even read.
    monkeypatch.setenv("TRLC_GUI_PYTHON", "/named/python3")
    assert expected_python(tmp_path) == "/named/python3"


def test_the_expected_python_of_a_path_is_that_path(tmp_path, monkeypatch):
    # lobster-trace: TRLC_GUI.Python_With_Tk
    monkeypatch.delenv("TRLC_GUI_PYTHON", raising=False)
    (tmp_path / ".python-version").write_text("/some/python3\n")
    assert expected_python(tmp_path) == "/some/python3"


def test_the_expected_python_of_a_version_is_uvs_build(tmp_path, monkeypatch):
    # lobster-trace: TRLC_GUI.Python_With_Tk
    # A stand-in uv that answers only the question scripts/check asks.
    monkeypatch.delenv("TRLC_GUI_PYTHON", raising=False)
    (tmp_path / ".python-version").write_text("3.12\n")
    uv = tmp_path / "uv"
    uv.write_text('#!/bin/sh\n'
                  '[ "$*" = "python find --system --managed-python 3.12" ] '
                  '&& echo /uvs/python3\n')
    uv.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert expected_python(tmp_path) == "/uvs/python3"
