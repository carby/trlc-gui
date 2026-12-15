"""Installing trlc-gui gives a trlc-gui command (Command_Line_Launch; test
plan, section 4.5): build the wheel, install it as a uv tool into a
temporary directory, and run the command by name from another directory,
with no virtual environment active and no Python named.

uv installs the dependencies from its cache, which `uv sync` filled, so
the test needs no network. It uses the interpreter running the tests: uv's
default may be one trlc can't install on, such as a free-threaded build,
for which cvc5 has no wheels.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def installed(tmp_path_factory):
    """The directory with the installed trlc-gui command in it."""
    where = tmp_path_factory.mktemp("install")
    subprocess.run(["uv", "build", "--offline", "--wheel", "--quiet",
                    "--out-dir", where / "dist", ROOT], check=True)
    wheel, = (where / "dist").glob("trlc_gui-*.whl")
    env = dict(os.environ, UV_TOOL_DIR=str(where / "tools"),
               UV_TOOL_BIN_DIR=str(where / "bin"))
    subprocess.run(["uv", "tool", "install", "--offline", "--quiet",
                    "--python", sys.executable, wheel],
                   check=True, env=env)
    return where


def run(installed, *args):
    """Run trlc-gui as a user would: by name, from another directory, with
    only the tool directory and the system's on the PATH."""
    env = {"HOME": os.environ["HOME"],
           "PATH": os.pathsep.join([str(installed / "bin"), "/usr/bin",
                                    "/bin"])}
    elsewhere = installed / "elsewhere"
    elsewhere.mkdir(exist_ok=True)
    return subprocess.run(["trlc-gui", *args], cwd=elsewhere, env=env,
                          capture_output=True, text=True, timeout=60)


def test_the_command_runs_from_any_directory(installed):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    result = run(installed, "--help")
    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout.startswith("usage: trlc-gui")


def test_the_installed_command_reaches_tkinter(installed):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    # Past the arguments, with tkinter imported: without a display it can
    # only say so, which it does without a stack trace.
    result = run(installed)
    assert result.returncode == 1
    assert result.stderr.startswith("trlc-gui: cannot open a window:")
    assert "Traceback" not in result.stderr


def test_the_installed_package_has_the_whole_application(installed):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    # The wheel holds every module, and the tool's environment trlc: the
    # tool's own Python imports them, as the window would.
    python = installed / "tools" / "trlc-gui" / "bin" / "python"
    result = subprocess.run(
        [python, "-c", "import trlc_gui.ui.app, trlc_gui.model.loader"],
        cwd=installed, capture_output=True, text=True)
    assert (result.returncode, result.stderr) == (0, "")
