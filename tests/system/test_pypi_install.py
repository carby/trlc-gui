"""Install trlc-gui as from PyPI (Install_From_PyPI; process activity
diagram 7; test plan, section 4.5).

For each way, pip, uv pip and uv tool, the diagram's commands (conftest)
install the latest release, update it to a newer one and uninstall it, each
run by sh as written. pip and uv pip run in an active virtual environment on
the Python under test, and uv tool with that Python as python3 on the PATH
and no environment active.

A directory of wheels, built from a copy of the checkout, stands in for
PyPI: it is named in UV_FIND_LINKS and PIP_FIND_LINKS. Their versions,
9999.0.N and then 9999.1.N, are ones no release will reach, as the package
index is searched too: trlc comes from there, so the test needs the network
unless the caches have what it takes. N is new for each run, as uv installs
its cached copy of a wheel rebuilt with the same version. So each run leaves
two small wheels in uv's cache.

Tools and environments go to a temporary directory. The environment of the
commands holds little of the user's: the home and cache directories and how
to reach the index. The three ways run at the same time, each once, in the
fixture, which records what each step gave. Written against uv 0.14.
"""

import json
import os
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from conftest import PYPI_COMMANDS, expected_python

ROOT = Path(__file__).resolve().parents[2]

# The user's variables that the commands get, if set: by name, by how the
# name starts, and the proxy variables.
KEPT = ("HOME", "UV_CACHE_DIR", "XDG_CACHE_HOME", "PIP_CACHE_DIR",
        "SSL_CERT_FILE")
INDEX = ("UV_INDEX", "UV_DEFAULT_INDEX", "UV_EXTRA_INDEX_URL",
         "PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL")

# What tells one Python from another.
ASK = "import json, sys; print(json.dumps([sys.version, sys.base_prefix]))"

QUICK, SLOW = 60, 600  # seconds: probes; builds and installs


def user_environment():
    """What the commands get of the user's environment."""
    return {name: value for name, value in os.environ.items()
            if name in KEPT or name.upper().endswith("_PROXY")
            or (name.startswith(INDEX) and name != "UV_INDEX_STRATEGY")}


def build_wheels(uv, where, number):
    """Build the wheels of two releases, from a copy, so the build can't
    write into the checkout. Returns the directory with the older one, and
    the one with both."""
    source = where / "source"
    source.mkdir()
    for name in ("pyproject.toml", "LICENSE", "README.md"):
        shutil.copy(ROOT / name, source)
    shutil.copytree(ROOT / "src", source / "src",
                    ignore=shutil.ignore_patterns("__pycache__"))
    project = (source / "pyproject.toml").read_text()
    older, both = where / "older", where / "both"
    for version, directory in ((f"9999.0.{number}", older),
                               (f"9999.1.{number}", both)):
        changed, found = re.subn(r'(?m)^version = ".*"$',
                                 f'version = "{version}"', project)
        assert found == 1
        (source / "pyproject.toml").write_text(changed)
        # uv's own build backend: no network.
        subprocess.run([uv, "build", "--offline", "--wheel", "--quiet",
                        "--out-dir", directory, source],
                       check=True, timeout=SLOW)
    for wheel in older.glob("*.whl"):
        shutil.copy(wheel, both)
    return older, both


def install_update_uninstall(way, where, python, tools, older, both):
    """Run one way's commands, and return what each step gave."""
    where.mkdir()
    env = user_environment()
    env.update(UV_TOOL_DIR=str(where / "tools"),
               UV_TOOL_BIN_DIR=str(where / "bin"),
               PIP_DISABLE_PIP_VERSION_CHECK="1")
    uv_version = subprocess.run(
        [tools / "uv", "--version"], capture_output=True, text=True,
        env=env).stdout.strip()

    def step(*args, timeout=QUICK, **options):
        """Run one step; if it fails, say which, with its stderr and the
        uv version, as a newer uv may behave differently."""
        done = subprocess.run(args, cwd=where, env=env, capture_output=True,
                              text=True, timeout=timeout, **options)
        if done.returncode != 0:
            pytest.fail(f"{way}: {' '.join(map(str, args))} failed, with"
                        f" {uv_version}:\n{done.stderr}", pytrace=False)
        return done

    # uv's own directory isn't on the PATH, only a link to uv: it can hold
    # the developer's own trlc-gui.
    path = [str(tools), "/usr/bin", "/bin"]
    if way == "uv tool":
        installed_in = where / "tools" / "trlc-gui"
        env["PATH"] = os.pathsep.join([str(where / "bin"), *path])
    else:
        installed_in = where / "venv"
        step(str(tools / "uv"), "venv", "--quiet", "--seed", "--python",
             python, str(installed_in), timeout=SLOW)
        env["VIRTUAL_ENV"] = str(installed_in)
        env["PATH"] = os.pathsep.join([str(installed_in / "bin"), *path])

    def command(name, wheels, **options):
        """Run one command of the diagram, as written."""
        env["UV_FIND_LINKS"] = env["PIP_FIND_LINKS"] = str(wheels)
        step("sh", "-c", PYPI_COMMANDS[way][name], timeout=SLOW, **options)

    def look():
        """The command's versions, and the Python it runs on."""
        return {
            "versions": step("sh", "-c", "trlc-gui --version").stdout,
            "python": json.loads(step(str(installed_in / "bin" / "python"),
                                      "-I", "-c", ASK).stdout)}

    seen = {}
    command("install", older)
    seen["installed"] = look()
    seen["no_display"] = subprocess.run(
        ["sh", "-c", "trlc-gui"], cwd=where, env=env, capture_output=True,
        text=True, timeout=QUICK)
    command("update", both)
    seen["updated"] = look()
    # pip asks before it uninstalls.
    command("uninstall", both, input="y\n" if way == "pip" else "")
    seen["left"] = shutil.which("trlc-gui", path=env["PATH"])
    return seen


@pytest.fixture(scope="module")
def flows(tmp_path_factory):
    """Each way's install, update and uninstall, as process activity
    diagram 7 has them, the Python under test, and the run's N."""
    uv = shutil.which("uv")
    if uv is None:
        pytest.fail("the PyPI install test needs uv on the PATH",
                    pytrace=False)
    python = expected_python()
    asked = subprocess.run([python, "-I", "-c", ASK], check=True,
                           capture_output=True, text=True, timeout=QUICK)
    version, base = json.loads(asked.stdout)
    where = tmp_path_factory.mktemp("pypi-install")
    number = time.time_ns()
    older, both = build_wheels(uv, where, number)
    # uv, and the Python under test as python3: of its own installation,
    # not of an environment on it.
    tools = where / "path"
    tools.mkdir()
    (tools / "uv").symlink_to(uv)
    minor = ".".join(version.split(".")[:2])
    (tools / "python3").symlink_to(Path(base) / "bin" / f"python{minor}")
    with ThreadPoolExecutor() as pool:
        running = {way: pool.submit(install_update_uninstall, way,
                                    where / way.replace(" ", "-"), python,
                                    tools, older, both)
                   for way in PYPI_COMMANDS}
    return {"ways": {way: run.result() for way, run in running.items()},
            "python": (version, Path(base).resolve()), "number": number}


@pytest.mark.parametrize("way", PYPI_COMMANDS)
def test_the_update_brings_the_newer_release(flows, way):
    # lobster-trace: TRLC_GUI_Process.Install_From_PyPI
    # lobster-trace: TRLC_GUI_Process.Working_Instructions
    seen, number = flows["ways"][way], flows["number"]
    for after, release in (("installed", f"9999.0.{number}"),
                           ("updated", f"9999.1.{number}")):
        first_line = seen[after]["versions"].splitlines()[0]
        assert first_line == f"trlc-gui {release}"


@pytest.mark.parametrize("way", PYPI_COMMANDS)
def test_it_runs_on_the_python_under_test(flows, way):
    # lobster-trace: TRLC_GUI_Process.Install_From_PyPI
    # Before the update and after it.
    for after in ("installed", "updated"):
        version, base = flows["ways"][way][after]["python"]
        assert (version, Path(base).resolve()) == flows["python"]


@pytest.mark.parametrize("way", PYPI_COMMANDS)
def test_the_uninstall_removes_the_command(flows, way):
    # lobster-trace: TRLC_GUI_Process.Install_From_PyPI
    # lobster-trace: TRLC_GUI_Process.Working_Instructions
    assert flows["ways"][way]["left"] is None


@pytest.mark.parametrize("way", PYPI_COMMANDS)
def test_the_command_runs_by_name(flows, way):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    # lobster-trace: TRLC_GUI_Process.Working_Instructions
    # There is no display, so it can only say so.
    done = flows["ways"][way]["no_display"]
    assert done.returncode == 1
    assert done.stderr.startswith("trlc-gui: cannot open a window:")
    assert "Traceback" not in done.stderr


def test_no_command_names_a_python_version():
    # lobster-trace: TRLC_GUI_Process.Install_From_PyPI
    # "python3" names none; any other digit would.
    for commands in PYPI_COMMANDS.values():
        for command in commands.values():
            assert not re.search(r"\d", command.replace("python3", "python"))
