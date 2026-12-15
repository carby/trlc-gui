"""Installing trlc-gui gives a trlc-gui command (Command_Line_Launch; test
plan, section 4.5): build the wheel, install it as a uv tool into a
temporary directory, and run the command by name from another directory,
with no virtual environment active and no Python named.

The dependencies are held to the versions in uv.lock, so what is
installed is what the other tests ran with. A tool install resolves from
the package index, not the lock, so it may use the network when uv's cache
doesn't have the index pages: `uv sync` alone doesn't fill them. It uses
the interpreter running the tests: uv's default may be one trlc can't
install on, such as a free-threaded build, for which cvc5 has no wheels.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def installed(tmp_path_factory):
    """The directory with the installed trlc-gui command in it."""
    uv = shutil.which("uv")
    if uv is None:
        pytest.fail("the installability test needs uv on the PATH",
                    pytrace=False)
    where = tmp_path_factory.mktemp("install")
    # uv's own build backend: no network.
    subprocess.run([uv, "build", "--offline", "--wheel", "--quiet",
                    "--out-dir", where / "dist", ROOT],
                   check=True, timeout=300)
    wheel, = (where / "dist").glob("trlc_gui-*.whl")
    locked = where / "locked.txt"
    subprocess.run([uv, "export", "--frozen", "--no-dev", "--no-emit-project",
                    "--no-hashes", "--quiet", "--project", ROOT,
                    "--output-file", locked], check=True, timeout=300)
    env = dict(os.environ, UV_TOOL_DIR=str(where / "tools"),
               UV_TOOL_BIN_DIR=str(where / "bin"))
    subprocess.run([uv, "tool", "install", "--quiet", "--constraints", locked,
                    "--python", sys.executable, wheel],
                   check=True, env=env, timeout=300)
    return where


def run(installed, *args):
    """Run trlc-gui as a user would: by name, from another directory, with
    only the tool directory and the system's on the PATH."""
    env = {"PATH": os.pathsep.join([str(installed / "bin"), "/usr/bin",
                                    "/bin"])}
    elsewhere = installed / "elsewhere"
    elsewhere.mkdir(exist_ok=True)
    return subprocess.run(["trlc-gui", *args], cwd=elsewhere, env=env,
                          capture_output=True, text=True, timeout=60)


def test_the_command_runs_from_any_directory(installed):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    # lobster-trace: TRLC_GUI.Command_Line_Options
    # run() passes only PATH, so there is no display: exit 0 with nothing
    # on stderr means --help returned before trying to open a window.
    result = run(installed, "--help")
    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout.startswith("usage: trlc-gui")


def test_the_installed_command_shows_its_versions(installed):
    # lobster-trace: TRLC_GUI.Command_Line_Options
    # From the installed package's metadata. run() passes only PATH, so
    # there is no display: it prints and exits, opening no window.
    from importlib.metadata import version

    result = run(installed, "--version")
    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout == (f"trlc-gui {version('trlc-gui')}\n"
                             f"trlc {version('trlc')}\n")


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
    # uv's layout of a tool's environment.
    python = installed / "tools" / "trlc-gui" / "bin" / "python"
    result = subprocess.run(
        [python, "-c", "import trlc_gui.ui.app, trlc_gui.model.loader"],
        cwd=installed, capture_output=True, text=True)
    assert (result.returncode, result.stderr) == (0, "")
