"""Install trlc-gui from a clone, as a user would (Local_Build_And_Install;
process activity diagram 3; test plan, section 4.5).

From a git clone of the commit under test, with uv's commands only:
`uv build` gives the wheel and the sdist; `uv tool install
--managed-python --python 3.13 <clone>` installs the trlc-gui command on
uv's own Python 3.13, with its Tkinter and Tcl/Tk; after a `git pull`,
`uv tool upgrade --reinstall trlc-gui` installs the new code, each time, on
the same Python; `uv tool uninstall trlc-gui` removes it. The commands are
the README's (conftest), with the clone for ".". The README's `uv python
upgrade` isn't run: it would change the developer's Pythons.

When UV_PYTHON names another Python, as scripts/check --python has it, the
install is on that one instead, by its path.

Unlike test_install.py, the install isn't held to uv.lock: it resolves
from the package index within pyproject.toml's ranges, as an install
from PyPI will, so this test needs the network unless uv's cache has the
index pages. Tools and their commands go to a temporary directory. The
environment is cleared of what would steer uv or git away from what the
user runs; the user's uv configuration file, like their choice of index,
is trusted.

The clone is of the committed HEAD: changes not committed aren't in it,
as they wouldn't be in a user's clone. HEAD may be on no branch, as in the
merge gate, so the stand-in for the repository the user pulls from puts
it on one. The whole flow runs once, in the fixture, which records what
each step gave; each test checks one step. Written against uv 0.14.
"""

import email
import json
import os
import shlex
import shutil
import subprocess
import tarfile
import tomllib
import zipfile
from pathlib import Path

import pytest
from conftest import (
    README_INSTALL,
    README_UNINSTALL,
    README_UPGRADE,
    expected_python,
)
from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[2]

# What could steer uv away from the command the user runs: an active
# environment, and settings for the Python, the resolution and the build.
# The user's index and cache settings stay. And what could steer git away
# from the repositories the test makes.
STEERING = (
    "VIRTUAL_ENV", "PYTHONPATH", "PYTHONHOME",
    "UV_PYTHON", "UV_MANAGED_PYTHON", "UV_NO_MANAGED_PYTHON",
    "UV_PYTHON_PREFERENCE", "UV_PYTHON_DOWNLOADS",
    "UV_CONSTRAINT", "UV_OVERRIDE", "UV_BUILD_CONSTRAINT",
    "UV_RESOLUTION", "UV_PRERELEASE", "UV_EXCLUDE_NEWER",
    "UV_INDEX_STRATEGY", "UV_NO_SOURCES",
    "UV_NO_BINARY", "UV_NO_BUILD", "UV_NO_BUILD_ISOLATION",
    "UV_PROJECT", "UV_CONFIG_FILE", "UV_OFFLINE", "UV_FROZEN", "UV_LOCKED",
    "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX",
    "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT",
)

# Run with -I, so nothing in the environment or the current directory can
# stand in for the installed package. Tcl's library is where the Tcl/Tk
# that _tkinter loaded lives; no display needed.
PROBE = ("import importlib.metadata as m, json, sys, tkinter, trlc_gui\n"
         "print(json.dumps({'version': sys.version_info[:2],"
         " 'base': sys.base_prefix, 'tk': tkinter.TkVersion,"
         " 'tcl': tkinter.Tcl().eval('info library'),"
         " 'trlc': m.version('trlc'),"
         " 'pulled': getattr(trlc_gui, 'PULLED', 0)}))\n")

# The same three facts from that Python itself.
ASK = ("import json, sys, tkinter\n"
       "print(json.dumps({'version': sys.version_info[:2],"
       " 'base': sys.base_prefix,"
       " 'tcl': tkinter.Tcl().eval('info library')}))\n")

QUICK, SLOW = 60, 600  # seconds: git and probes; builds and installs


@pytest.fixture(scope="module")
def flow(tmp_path_factory):
    """Clone, build, install, pull a change and upgrade, twice, and
    uninstall, as process activity diagram 3 has them. Returns what each
    step gave."""
    uv = shutil.which("uv")
    if uv is None:
        pytest.fail("the local install test needs uv on the PATH",
                    pytrace=False)
    python = expected_python()
    # Read before the environment is cleared of it.
    named = os.environ.get("UV_PYTHON")
    where = tmp_path_factory.mktemp("local-install")
    env = {name: value for name, value in os.environ.items()
           if name not in STEERING}
    env.update(UV_TOOL_DIR=str(where / "tools"),
               UV_TOOL_BIN_DIR=str(where / "bin"),
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.com",
               GIT_COMMITTER_NAME="test",
               GIT_COMMITTER_EMAIL="test@example.com")
    uv_version = subprocess.run([uv, "--version"], capture_output=True,
                                text=True, env=env).stdout.strip()

    def step(*args, cwd=where, timeout=QUICK):
        """Run one step; if it fails, say which, with its stderr and the
        uv version, as a newer uv may behave differently."""
        done = subprocess.run(args, cwd=cwd, env=env, capture_output=True,
                              text=True, timeout=timeout)
        if done.returncode != 0:
            pytest.fail(f"{' '.join(map(str, args))} failed, with"
                        f" {uv_version}:\n{done.stderr}", pytrace=False)
        return done

    def readme_step(command, clone=None):
        """Run one of the README's command lines, with the clone for ".";
        with a Python named, that replaces the line's choice of one."""
        if named:
            command = command.replace("--managed-python --python 3.13",
                                      shlex.join(["--python", named]))
        program, *args = shlex.split(command)
        assert program == "uv"
        args = [str(clone) if arg == "." else arg for arg in args]
        return step(uv, *args, timeout=SLOW)

    # "upstream" stands for the repository the user clones and pulls from:
    # its HEAD on a branch, which the gate's commit is not.
    upstream, clone = where / "upstream", where / "clone"
    step("git", "clone", "--quiet", str(ROOT), str(upstream))
    step("git", "checkout", "--quiet", "-B", "main", cwd=upstream)
    step("git", "clone", "--quiet", "--branch", "main", str(upstream),
         str(clone))
    seen = {"head": step("git", "rev-parse", "HEAD", cwd=clone).stdout,
            "root_head": step("git", "rev-parse", "HEAD", cwd=ROOT).stdout}

    step(uv, "build", "--quiet", "--out-dir", str(where / "dist"),
         str(clone), timeout=SLOW)
    # uv also writes a .gitignore there.
    seen["dist"] = sorted(path.name for path in (where / "dist").iterdir()
                          if path.name.endswith((".whl", ".tar.gz")))

    tool_python = where / "tools" / "trlc-gui" / "bin" / "python"

    def probe():
        return json.loads(step(str(tool_python), "-I", "-c", PROBE).stdout)

    readme_step(README_INSTALL, clone)
    seen["installed"] = probe()
    seen["expected"] = json.loads(step(python, "-I", "-c", ASK).stdout)
    # Where uv keeps its own builds, if the install is to be on one.
    seen["uv_pythons"] = (
        None if named else step(uv, "python", "dir").stdout.strip())
    seen["receipt"] = tomllib.loads(
        (where / "tools" / "trlc-gui" / "uv-receipt.toml").read_text())
    seen["help"] = subprocess.run(
        ["trlc-gui", "--help"], cwd=where, capture_output=True, text=True,
        env={"PATH": os.pathsep.join([str(where / "bin"), "/usr/bin",
                                      "/bin"])},
        timeout=QUICK)

    # A change upstream, pulled into the clone and installed; twice, as
    # uv tool upgrade without --reinstall installs only the first.
    init = upstream / "src" / "trlc_gui" / "__init__.py"
    seen["upgraded"] = []
    for pull in (1, 2):
        init.write_text(init.read_text() + f"\nPULLED = {pull}\n")
        step("git", "-c", "commit.gpgsign=false", "commit", "--quiet",
             "--no-verify", "--all", "--message", f"change {pull}",
             cwd=upstream)
        step("git", "pull", "--quiet", "--ff-only", cwd=clone)
        readme_step(README_UPGRADE)
        seen["upgraded"].append(probe())

    readme_step(README_UNINSTALL)
    seen["left"] = {"bin": sorted(p.name for p in (where / "bin").iterdir()),
                    "tool": (where / "tools" / "trlc-gui").exists()}
    seen["where"] = where
    return seen


def on_the_expected_python(installed, flow):
    """The tool runs on the Python it was installed with, and on that
    Python's Tcl/Tk: by default uv's own 3.13."""
    expected = flow["expected"]
    assert installed["version"] == expected["version"]
    assert installed["base"] == expected["base"]
    assert installed["tcl"] == expected["tcl"]
    if flow["uv_pythons"] is not None:
        assert installed["version"] == [3, 13]
        assert Path(installed["base"]).resolve().is_relative_to(
            Path(flow["uv_pythons"]).resolve())


def test_the_clone_is_of_the_commit_under_test(flow):
    # lobster-trace: TRLC_GUI_Process.Local_Build_And_Install
    assert flow["head"] == flow["root_head"]


def test_uv_build_gives_a_wheel_and_an_sdist(flow):
    # lobster-trace: TRLC_GUI_Process.Local_Build_And_Install
    version = tomllib.loads(
        (ROOT / "pyproject.toml").read_text())["project"]["version"]
    assert flow["dist"] == [f"trlc_gui-{version}-py3-none-any.whl",
                            f"trlc_gui-{version}.tar.gz"]


def test_both_distributions_hold_the_whole_application(flow):
    # lobster-trace: TRLC_GUI_Process.Local_Build_And_Install
    # Every module in the clone, in both; no tests in the wheel (package
    # diagrams); the wheel names its command.
    dist = flow["where"] / "dist"
    clone = flow["where"] / "clone"
    modules = sorted(str(path.relative_to(clone / "src"))
                     for path in (clone / "src").rglob("*.py"))
    assert "trlc_gui/cli.py" in modules
    wheel, = dist.glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        entry_points, = [n for n in names if n.endswith("entry_points.txt")]
        scripts = archive.read(entry_points).decode()
    assert sorted(n for n in names if n.endswith(".py")) == modules
    assert "trlc-gui = trlc_gui.cli:main" in scripts
    sdist, = dist.glob("*.tar.gz")
    with tarfile.open(sdist) as archive:
        top = archive.getnames()[0].split("/")[0]
        names = archive.getnames()
    assert f"{top}/pyproject.toml" in names
    assert sorted(n.removeprefix(f"{top}/src/") for n in names
                  if n.startswith(f"{top}/src/") and n.endswith(".py")
                  ) == modules


def test_the_install_uses_the_expected_python_and_its_tk(flow):
    # lobster-trace: TRLC_GUI_Process.Local_Build_And_Install
    # lobster-trace: TRLC_GUI.Python_With_Tk
    installed = flow["installed"]
    on_the_expected_python(installed, flow)
    assert installed["tk"] >= 8.6


def test_the_install_resolves_from_the_index_not_the_lock(flow):
    # lobster-trace: TRLC_GUI_Process.Local_Build_And_Install
    # The receipt is what uv tool upgrade installs again: the clone, with
    # no constraints or overrides, so trlc comes from pyproject.toml's
    # range.
    tool = flow["receipt"]["tool"]
    assert tool["requirements"] == [
        {"name": "trlc-gui", "directory": str(flow["where"] / "clone")}]
    assert not {"constraints", "overrides"} & set(tool)
    dependencies = tomllib.loads(
        (ROOT / "pyproject.toml").read_text())["project"]["dependencies"]
    trlc, = [requirement for requirement in map(Requirement, dependencies)
             if requirement.name == "trlc"]
    assert flow["installed"]["trlc"] in trlc.specifier


def test_both_distributions_come_with_the_license(flow):
    # lobster-trace: TRLC_GUI_Process.License
    # That the file is there, not what it says.
    dist = flow["where"] / "dist"
    wheel, = dist.glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        info, = {name.split("/")[0] for name in archive.namelist()
                 if name.split("/")[0].endswith(".dist-info")}
        assert f"{info}/licenses/LICENSE" in archive.namelist()
        metadata = [archive.read(f"{info}/METADATA")]
    sdist, = dist.glob("*.tar.gz")
    with tarfile.open(sdist) as archive:
        top = archive.getnames()[0].split("/")[0]
        assert f"{top}/LICENSE" in archive.getnames()
        metadata.append(archive.extractfile(f"{top}/PKG-INFO").read())
    for text in metadata:
        fields = email.message_from_bytes(text)
        assert fields["License-Expression"] == "GPL-3.0-or-later"
        assert fields.get_all("License-File") == ["LICENSE"]


def test_the_installed_command_runs_by_name(flow):
    # lobster-trace: TRLC_GUI_Process.Local_Build_And_Install
    done = flow["help"]
    assert (done.returncode, done.stderr) == (0, "")
    assert done.stdout.startswith("usage: trlc-gui")


def test_uv_tool_upgrade_reinstall_installs_each_pulled_change(flow):
    # lobster-trace: TRLC_GUI_Process.Local_Build_And_Install
    # lobster-trace: TRLC_GUI_Process.Getting_Started_Guide
    # The README's update command, on the same Python still.
    assert flow["installed"]["pulled"] == 0
    assert [upgraded["pulled"] for upgraded in flow["upgraded"]] == [1, 2]
    for upgraded in flow["upgraded"]:
        on_the_expected_python(upgraded, flow)


def test_uv_tool_uninstall_removes_the_command(flow):
    # lobster-trace: TRLC_GUI_Process.Local_Build_And_Install
    assert flow["left"] == {"bin": [], "tool": False}
