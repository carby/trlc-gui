"""Installing trlc-gui gives a trlc-gui command (Command_Line_Launch; test
plan, section 4.5): build the wheel, install it as a uv tool into a
temporary directory, and run the command by name from another directory,
with no virtual environment active and no Python named.

The same wheel is also installed into a virtual environment, as pip would
from PyPI, and its metadata is checked to ask for nothing but Python 3.11
or newer and trlc: what pins this project to uv's own Python 3.13 stays
out of the package.

The dependencies are held to the versions in uv.lock, so what is
installed is what the other tests ran with. A tool install resolves from
the package index, not the lock, so it may use the network when uv's cache
doesn't have the index pages: `uv sync` alone doesn't fill them. It uses
the interpreter running the tests: uv's default may be one trlc can't
install on, such as a free-threaded build, for which cvc5 has no wheels.
"""

import email
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def installed(tmp_path_factory):
    """The directory with the installed trlc-gui command in it."""
    uv = shutil.which("uv")
    if uv is None:
        pytest.fail("the installability test needs uv on the PATH",
                    pytrace=False)
    where = tmp_path_factory.mktemp("install")
    # From a copy, so the build can't write into the checkout.
    source = where / "source"
    source.mkdir()
    for name in ("pyproject.toml", "LICENSE", "README.md"):
        shutil.copy(ROOT / name, source)
    shutil.copytree(ROOT / "src", source / "src",
                    ignore=shutil.ignore_patterns("__pycache__"))
    # uv's own build backend: no network.
    subprocess.run([uv, "build", "--offline", "--wheel", "--quiet",
                    "--out-dir", where / "dist", source],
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


@pytest.fixture(scope="module")
def venv_command(installed):
    """The trlc-gui command of the same wheel in a virtual environment,
    with the same versions of the dependencies. uv installs what pip would,
    and needs no python3-venv package."""
    uv = shutil.which("uv")
    venv = installed / "venv"
    wheel, = (installed / "dist").glob("trlc_gui-*.whl")
    subprocess.run([uv, "venv", "--quiet", "--python", sys.executable, venv],
                   check=True, timeout=300)
    subprocess.run([uv, "pip", "install", "--quiet", "--python",
                    venv / "bin" / "python", "--constraints",
                    installed / "locked.txt", wheel],
                   check=True, timeout=300)
    return venv / "bin" / "trlc-gui"


def run(installed, *args, cwd=None):
    """Run trlc-gui as a user would: by name, from another directory, or
    else cwd, with only the tool directory and the system's on the PATH."""
    env = {"PATH": os.pathsep.join([str(installed / "bin"), "/usr/bin",
                                    "/bin"])}
    if cwd is None:
        cwd = installed / "elsewhere"
        cwd.mkdir(exist_ok=True)
    return subprocess.run(["trlc-gui", *args], cwd=cwd, env=env,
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


def plant_modules(directory, log):
    """Fill directory with modules named as those trlc-gui imports, which
    each add their name to log if imported."""
    for name in ("tkinter.py", "trlc.py", "trlc_gui/__init__.py"):
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"open({str(log)!r}, 'a').write({name + chr(10)!r})\n")


def test_the_installed_command_reaches_tkinter(installed):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    # lobster-trace: TRLC_GUI.No_Code_From_Current_Directory
    # Past the arguments, with tkinter imported: without a display it can
    # only say so, which it does without a stack trace. The modules planted
    # in the current directory aren't imported.
    planted, log = installed / "planted", installed / "planted.log"
    plant_modules(planted, log)
    result = run(installed, cwd=planted)
    assert not log.exists(), f"planted modules run: {log.read_text()}"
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


def run_in_venv(command, *args):
    """Run the command by its path, with no environment activated and no
    display."""
    return subprocess.run(
        [command, *args], cwd=command.parent, capture_output=True, text=True,
        env={"PATH": os.pathsep.join(["/usr/bin", "/bin"])}, timeout=60)


def test_the_wheel_installs_into_a_virtual_environment(venv_command):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    result = run_in_venv(venv_command, "--help")
    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout.startswith("usage: trlc-gui")


def test_the_command_in_a_virtual_environment_reaches_tkinter(venv_command):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    result = run_in_venv(venv_command)
    assert result.returncode == 1
    assert result.stderr.startswith("trlc-gui: cannot open a window:")
    assert "Traceback" not in result.stderr


def test_the_wheel_asks_for_python_311_or_newer_and_trlc_only(installed):
    # lobster-trace: TRLC_GUI.Python_Project
    # lobster-trace: TRLC_GUI.Minimal_Dependencies
    wheel, = (installed / "dist").glob("trlc_gui-*.whl")
    with zipfile.ZipFile(wheel) as archive:
        name, = [n for n in archive.namelist()
                 if n.endswith(".dist-info/METADATA")]
        metadata = email.message_from_bytes(archive.read(name))
    assert metadata["Requires-Python"] == ">=3.11"
    required, = metadata.get_all("Requires-Dist")
    assert Requirement(required).name == "trlc"
