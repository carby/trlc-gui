"""scripts/release, which decides what gets published and tags it
(Release_On_Package_Change, Semantic_Version). A mistake in it could publish a
version that nobody asked for, or leave a change unreleased without a word, or
give away the key that makes version tags.

The script runs in real git repositories, each made for its run, against a
stand-in gh that knows which tags have a GitHub release. Only git and that gh
are on its PATH, and it has a HOME of its own, so neither the user's git
configuration nor the real login is used. The runs are listed in SCENARIOS and
all made side by side, and the tests only look at what they gave.

`tag` runs against a local repository in GitHub's place, listed in TAG_RUNS.
git's insteadOf turns GitHub's https address into it, and a stand-in ssh,
which notes what it got, hands a push to it. The ssh address stays as it is,
or ssh wouldn't run at all.
"""

import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "release"
TOKEN = "job-token"

PYPROJECT = """\
[project]
name = "trlc-gui"
version = "0.0.0"
# A comment.
description = "A browser"
requires-python = ">=3.11"
dependencies = ["trlc>=4.0.0,<5"]

[project.urls]
Repository = "https://example.org/repository"

[project.scripts]
trlc-gui = "trlc_gui.cli:main"

[build-system]
requires = ["uv_build>=0.11,<0.15"]
build-backend = "uv_build"

[dependency-groups]
dev = ["pytest"]

[tool.uv]
required-version = ">=0.14.0"

[tool.coverage.run]
branch = true
"""
FILES = {
    "pyproject.toml": PYPROJECT,
    "src/trlc_gui/__init__.py": "one\n",
    "LICENSE": "GPL\n",
    "README.md": "Read me\n",
    "uv.lock": "lock\n",
    "tests/test_it.py": "test\n",
    "docs/design.md": "design\n",
}

GH = r'''
import json, os, sys

HERE = __file__.rsplit("/", 2)[0]
with open(HERE + "/state.json") as file:
    state = json.load(file)


def answer(status, text):
    sys.stdout.write(f"HTTP/2.0 {status} Reason\n\n{text}")
    if status >= 300:
        sys.stderr.write(f"gh: stand-in says no (HTTP {status})\n")
        sys.exit(1)
    sys.exit(0)


args = sys.argv[1:]
if args[:5] != ["api", "--hostname", "github.com", "-i", "-X"] or args[7:]:
    sys.exit(f"stand-in: unexpected arguments {args}")
method, path = args[5], args[6]
with open(HERE + "/log", "a") as log:
    log.write(json.dumps([method, path, os.environ.get("GH_TOKEN")]) + "\n")

fault = state["fault"]
if fault == "network":
    sys.stderr.write("error connecting to api.github.com\n")
    sys.exit(1)
if fault == "garbage":
    answer(200, "not JSON")
if fault == "empty":
    answer(200, "")
if fault:
    answer(fault, "{}")
tag = path.rsplit("/", 1)[1]
if tag in state["released"]:
    answer(200, json.dumps({"tag_name": tag}))
answer(404, "{}")
'''


def environment(home, path):
    """All that git and the script get: none of the user's."""
    return {"PATH": str(path), "HOME": str(home),
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "A", "GIT_AUTHOR_EMAIL": "a@example.org",
            "GIT_COMMITTER_NAME": "A", "GIT_COMMITTER_EMAIL": "a@example.org"}


def git(repository, *arguments):
    done = subprocess.run(
        ["git", *arguments], cwd=repository, check=True, capture_output=True,
        text=True, env=environment(repository.parent, os.environ["PATH"]))
    return done.stdout.strip()


def write(repository, files):
    """None for a file that is to go."""
    for name, text in files.items():
        path = repository / name
        if text is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)


# The steps that make a scenario's repository, after the first commit.
def commit(files=None, message="Change"):
    def step(repository):
        write(repository, files or {})
        git(repository, "add", "--all")
        git(repository, "commit", "--quiet", "--allow-empty", "-m", message)
    return step


def tag(name, *options):
    return lambda repository: git(repository, "tag", *options, name)


def on_a_branch(*steps):
    """Steps on a branch that master doesn't get."""
    def step(repository):
        git(repository, "switch", "--quiet", "--create", "other")
        for other in steps:
            other(repository)
        git(repository, "switch", "--quiet", "master")
    return step


def merge_the_branch(repository):
    git(repository, "merge", "--quiet", "--no-ff", "-m", "Merge", "other")


def uncommitted(files):
    return lambda repository: write(repository, files)


def lose(name):
    """Takes an object away, so that git can't read it."""
    def step(repository):
        found = git(repository, "rev-parse", name)
        (repository / ".git/objects" / found[:2] / found[2:]).unlink()
    return step


def toml(old, new):
    assert PYPROJECT.count(old) == 1, old
    return commit({"pyproject.toml": PYPROJECT.replace(old, new)})


SOURCE = commit({"src/trlc_gui/__init__.py": "two\n"})
# What makes a new release, and what doesn't.
CHANGED = {
    "a source file": SOURCE,
    "a new source file": commit({"src/trlc_gui/more.py": "more\n"}),
    "a source file gone": commit({"src/trlc_gui/__init__.py": None}),
    "the license": commit({"LICENSE": "MIT\n"}),
    "the project's metadata": toml("A browser", "A viewer"),
    "the Python versions": toml(">=3.11", ">=3.12"),
    "a dependency": toml("<5", "<6"),
    "a URL": toml("example.org/repository", "example.org/moved"),
    "the command": toml("cli:main", "cli:run"),
    "the build system": toml("<0.15", "<0.16"),
    "the build backend": toml('build-backend = "uv_build"',
                              'build-backend = "other"'),
    "the backend's settings": toml(
        "[tool.coverage.run]",
        '[tool.uv.build-backend]\nmodule-name = "other"\n\n'
        "[tool.coverage.run]"),
}
UNCHANGED = {
    "the README": commit({"README.md": "Read more\n"}),
    "the lock file": commit({"uv.lock": "locked\n"}),
    "a test": commit({"tests/test_it.py": "tests\n"}),
    "a document": commit({"docs/design.md": "redesign\n"}),
    "a development dependency": toml('["pytest"]', '["pytest", "pyyaml"]'),
    "uv's other settings": toml(">=0.14.0", ">=0.15.0"),
    "another tool's settings": toml("branch = true", "branch = false"),
    "a comment": toml("# A comment.", "# Another."),
    "the version": toml('"0.0.0"', '"9.9.9"'),
}


def scenario(*steps, tags=("v0.2.0",), released=("v0.2.0",), fault=None,
             env=None, base=True, start=".", shallow=False,
             arguments=("plan",)):
    """The first commit has the tags; then come the steps."""
    return {"steps": [*(tag(name) for name in tags), *steps],
            "released": list(released), "fault": fault, "env": env,
            "base": base, "start": start, "shallow": shallow,
            "arguments": list(arguments)}


ASKS = {part: commit(message=f"T\n\nRelease: {part}\nPull-request: #5")
        for part in ("major", "minor", "patch")}
WRONG = commit(message="T\n\nRelease: ##[error]secret")
SCENARIOS = {
    **{name: scenario(step) for name, step in (CHANGED | UNCHANGED).items()},
    "no tag": scenario(tags=()),
    "only tags that are no version": scenario(
        tags=("v1", "v1.0.0-rc1", "vtest")),
    "a tag without a release": scenario(released=()),
    "completed after other changes": scenario(
        commit({"README.md": "Read more\n"}), released=()),
    "an annotated tag without a release": scenario(
        tag("v0.3.0", "--annotate", "-m", "0.3.0"),
        commit({"docs/design.md": "redesign\n"}), released=()),
    "a tag with a release": scenario(),
    "overtaken": scenario(SOURCE, released=()),
    "a tag that master doesn't have": scenario(
        on_a_branch(SOURCE, tag("v9.9.9")), released=()),
    "tags that are no version": scenario(
        SOURCE, tag("v1"), tag("v1.0.0-rc1"), tag("vtest")),
    "ten is higher than nine": scenario(
        SOURCE, tag("v0.10.0"), commit({"LICENSE": "MIT\n"}),
        tags=("v0.9.0",)),
    "a minor since the tag": scenario(ASKS["minor"], SOURCE, ASKS["patch"]),
    "a major since the tag": scenario(ASKS["minor"], ASKS["major"], SOURCE),
    "a line before the tag": scenario(
        ASKS["major"], tag("v0.3.0"), SOURCE),
    "only master's own commits": scenario(
        on_a_branch(ASKS["major"]), SOURCE, merge_the_branch),
    "a line that isn't valid": scenario(SOURCE, WRONG),
    "a line that isn't valid, and a minor": scenario(
        ASKS["minor"], WRONG, SOURCE),
    "what isn't committed": scenario(uncommitted({
        "src/trlc_gui/__init__.py": "two\n", "LICENSE": "MIT\n",
        "pyproject.toml": PYPROJECT.replace("A browser", "A viewer")})),
    "started in a folder": scenario(SOURCE, start="src"),
    "the license, started in a folder": scenario(
        commit({"LICENSE": "MIT\n"}), start="src"),
    "another repository": scenario(env={"GITHUB_REPOSITORY": "o/fork"}),
    "by hand": scenario(env={}),
    "by hand, a release": scenario(SOURCE, env={}),
    **{f"GitHub: {fault}": scenario(fault=fault)
       for fault in (500, 403, "network", "garbage", "empty")},
    "not a checkout": scenario(tags=(), base=False),
    "a shallow checkout": scenario(SOURCE, shallow=True),
    "files that git can't read": scenario(SOURCE, lose("HEAD:src/trlc_gui")),
    "no pyproject.toml": scenario(commit({"pyproject.toml": None})),
    "a pyproject.toml that isn't TOML": scenario(
        commit({"pyproject.toml": "[project\n"})),
    "another command": scenario(arguments=("publish",)),
    "no command": scenario(arguments=()),
}


def run(where, base, gh, name):
    """One run: what it printed, what it wrote and what it asked GitHub."""
    wanted = SCENARIOS[name]
    home = where / "home"
    bin = where / "bin"
    bin.mkdir(parents=True)
    home.mkdir()
    (bin / "gh").symlink_to(gh)
    (bin / "git").symlink_to(shutil.which("git"))
    (where / "state.json").write_text(json.dumps(
        {"released": wanted["released"], "fault": wanted["fault"]}))
    repository = where / "repository"
    if wanted["base"]:
        shutil.copytree(base, repository, symlinks=True)
    else:
        repository.mkdir()
    for step in wanted["steps"]:
        step(repository)
    if wanted["shallow"]:
        git(where, "clone", "--quiet", "--depth", "1",
            f"file://{repository}", "shallow")
        repository = where / "shallow"

    output, summary = where / "output", where / "summary"
    env = wanted["env"]
    if env is None:
        env = {"GITHUB_REPOSITORY": "carby/trlc-gui", "GH_TOKEN": TOKEN,
               "GITHUB_OUTPUT": str(output),
               "GITHUB_STEP_SUMMARY": str(summary)}
    elif env:
        env = {"GITHUB_OUTPUT": str(output), **env}
    # The first stop of git's search, so that it can't find one above.
    env = {**environment(home, bin), "GIT_CEILING_DIRECTORIES": str(where),
           **env}
    before = set(where.rglob("*"))
    done = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *wanted["arguments"]],
        cwd=repository / wanted["start"], env=env, capture_output=True,
        text=True, timeout=120)

    def read(path):
        return path.read_text() if path.exists() else None

    def lines(path):
        return (read(path) or "").splitlines()

    def found(revision):
        try:
            return git(repository, "rev-parse", f"{revision}^{{commit}}")
        except subprocess.CalledProcessError:
            return None

    return {
        "code": done.returncode, "out": done.stdout, "err": done.stderr,
        "outputs": dict(line.split("=", 1) for line in lines(output)),
        "summary": read(summary),
        "requests": [json.loads(line) for line in lines(where / "log")],
        "written": {path.name for path in set(where.rglob("*")) - before},
        "head": found("HEAD"), "tagged": found("v0.2.0"),
        "newer": found("v0.3.0"),
        "wrong": [line.split()[0] for line in git(
            repository, "log", "--format=%h %s", "--abbrev=12",
            "--grep=##").splitlines()] if name.startswith("a line that")
        else [],
    }


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    where = tmp_path_factory.mktemp("release")
    gh = where / "gh"
    gh.write_text(f"#!{sys.executable} -SI\n{GH}")
    gh.chmod(0o755)
    base = where / "base"
    base.mkdir()
    git(base, "init", "--quiet", "--initial-branch=master")
    commit(FILES, "First")(base)
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {
            name: pool.submit(run, where / str(number), base, gh, name)
            for number, name in enumerate(SCENARIOS)}
        return {name: future.result() for name, future in futures.items()}


def planned(runs, name):
    """The version and the commit of a run that decided."""
    done = runs[name]
    assert done["code"] == 0, done["err"]
    assert set(done["outputs"]) == {"version", "commit"}, done["outputs"]
    return done["outputs"]["version"], done["outputs"]["commit"]


@pytest.mark.parametrize("name", CHANGED)
def test_a_change_to_what_users_install_is_released(runs, name):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    assert planned(runs, name) == ("0.2.1", runs[name]["head"])
    # The difference decides, whatever GitHub has.
    assert runs[name]["requests"] == []


@pytest.mark.parametrize("name", UNCHANGED)
def test_no_other_change_is_released(runs, name):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    assert planned(runs, name) == ("", "")
    assert runs[name]["requests"] == [[
        "GET", "repos/carby/trlc-gui/releases/tags/v0.2.0", TOKEN]]


@pytest.mark.parametrize("name", ["no tag", "only tags that are no version"])
def test_the_first_release_is_0_1_0(runs, name):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    assert planned(runs, name) == ("0.1.0", runs[name]["head"])
    assert runs[name]["requests"] == []


@pytest.mark.parametrize("name", [
    "a tag without a release", "completed after other changes"])
def test_a_tag_without_a_release_is_completed(runs, name):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    assert planned(runs, name) == ("0.2.0", runs[name]["tagged"])


def test_an_annotated_tag_gives_its_commit(runs):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    done = runs["an annotated tag without a release"]
    assert planned(runs, "an annotated tag without a release") == (
        "0.3.0", done["newer"])
    assert done["newer"] != done["head"]


def test_a_tag_with_a_release_leaves_nothing_to_do(runs):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    assert planned(runs, "a tag with a release") == ("", "")


@pytest.mark.parametrize("name, version", [
    ("overtaken", "0.2.1"),
    ("a tag that master doesn't have", None),
    ("tags that are no version", "0.2.1"),
    ("ten is higher than nine", "0.10.1"),
    ("a minor since the tag", "0.3.0"),
    ("a major since the tag", "1.0.0"),
    ("a line before the tag", "0.3.1"),
    ("only master's own commits", "0.2.1"),
])
def test_the_new_version_is_counted_from_the_latest_tag(runs, name, version):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    done = runs[name]
    if version is None:  # master's own tag has no release
        assert planned(runs, name) == ("0.2.0", done["tagged"])
    else:
        assert planned(runs, name) == (version, done["head"])


@pytest.mark.parametrize("name, version", [
    ("a line that isn't valid", "0.2.1"),
    ("a line that isn't valid, and a minor", "0.3.0"),
])
def test_a_line_that_is_not_valid_counts_as_a_patch(runs, name, version):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    done = runs[name]
    assert planned(runs, name) == (version, done["head"])
    [commit] = done["wrong"]
    [warning] = [line for line in done["out"].splitlines()
                 if line.startswith("::")]
    assert warning.startswith("::warning::") and commit in warning
    # The text stays out of the log.
    assert "secret" not in done["out"] and "##[" not in done["out"]


def test_only_what_is_committed_counts(runs):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    assert planned(runs, "what isn't committed") == ("", "")


def test_it_can_be_started_in_a_folder_of_the_checkout(runs):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    for name in "started in a folder", "the license, started in a folder":
        assert planned(runs, name) == ("0.2.1", runs[name]["head"])


@pytest.mark.parametrize("name, sentence", [
    ("a source file",
     "Release 0.2.1: what users install differs from v0.2.0."),
    ("no tag", "Release 0.1.0: master has no version tag yet."),
    ("a tag without a release",
     "Complete 0.2.0: v0.2.0 has no GitHub release."),
    ("a tag with a release",
     "Nothing to release: what users install is as in v0.2.0, which has its "
     "GitHub release."),
])
def test_it_says_what_it_decided_and_why(runs, name, sentence):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    assert runs[name]["out"] == f"{sentence}\n"
    assert runs[name]["summary"] == f"{sentence}\n"


def test_the_repository_is_the_one_that_github_names(runs):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    [[_, path, _]] = runs["another repository"]["requests"]
    assert path == "repos/o/fork/releases/tags/v0.2.0"


@pytest.mark.parametrize("name", ["by hand", "by hand, a release"])
def test_by_hand_it_only_says_what_it_would_do(runs, name):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    done = runs[name]
    assert done["code"] == 0, done["err"]
    assert done["out"].count("\n") == 1
    # The stand-in's log is the test's own.
    assert done["written"] <= {"log"}
    assert [path for _, path, _ in done["requests"]] == (
        ["repos/carby/trlc-gui/releases/tags/v0.2.0"]
        if name == "by hand" else [])


@pytest.mark.parametrize("name, words", [
    ("GitHub: 500", "failed with status 500"),
    ("GitHub: 403", "failed with status 403"),
    ("GitHub: network", "error connecting"),
    ("GitHub: garbage", "isn't JSON"),
    ("GitHub: empty", "isn't that release"),
    ("not a checkout", "not a git repository"),
    ("a shallow checkout", "shallow"),
    ("files that git can't read", "git diff failed"),
    ("no pyproject.toml", "git show failed"),
    ("a pyproject.toml that isn't TOML", "pyproject.toml at HEAD"),
])
def test_what_cannot_be_read_is_a_failure(runs, name, words):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    done = runs[name]
    assert done["code"] == 1, done["out"]
    assert done["err"].startswith("release: ") and words in done["err"]
    # Never "nothing to release".
    assert done["out"] == "" and done["outputs"] == {}
    assert done["summary"] is None


@pytest.mark.parametrize("name", ["another command", "no command"])
def test_there_is_no_other_command(runs, name):
    # lobster-exclude: the command line, not a requirement
    assert runs[name]["code"] == 2
    assert runs[name]["outputs"] == {} and runs[name]["requests"] == []


def test_the_script_can_be_run():
    # lobster-exclude: that the workflow can start it
    assert os.access(SCRIPT, os.X_OK)


KEY = ("-----BEGIN OPENSSH PRIVATE KEY-----\n"
       "bm90LWEta2V5LWJ1dC1hLXNlY3JldA\n"
       "-----END OPENSSH PRIVATE KEY-----")
HOST_KEY = ("github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0"
            "SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl\n")

SSH = r'''
import json, os, subprocess, sys

HERE = __file__.rsplit("/", 2)[0]
with open(HERE + "/ssh.json") as file:
    wanted = json.load(file)
args = sys.argv[1:]
key_file = args[args.index("-i") + 1]
[hosts] = [a.split("=", 1)[1] for a in args
           if a.startswith("UserKnownHostsFile=")]
with open(key_file) as file:
    key = file.read()
with open(hosts) as file:
    known = file.read()
with open(HERE + "/ssh.log", "a") as log:
    log.write(json.dumps({
        "args": args, "key_file": key_file, "hosts": hosts, "key": key,
        "mode": os.stat(key_file).st_mode & 0o777, "known": known}) + "\n")
if wanted["fault"]:
    # As bad as it could be: the error has the key in it.
    sys.stderr.write(f"stand-in ssh refuses\n{key}")
    sys.exit(255)
if wanted["meanwhile"]:
    # Another run's tag, after the script has looked.
    subprocess.run(["git", "--git-dir", HERE + "/remote", "tag",
                    *wanted["meanwhile"]], check=True)
os.execvp("git-receive-pack", ["git-receive-pack", HERE + "/remote"])
'''

# By hand, as the docstring of push_tag says.
BY_HAND = ("import os, runpy, sys\n"
           "runpy.run_path(sys.argv[1])['push_tag']('vtest', "
           "os.environ['COMMIT'])")


def remote_tag(name, revision="master", *options):
    return lambda remote: git(remote, "tag", *options, name, revision)


def annotated(name, revision="master"):
    return remote_tag(name, revision, "--annotate", "-m", name)


def refusing(remote):
    hook = remote / "hooks" / "pre-receive"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\necho 'the ruleset says no' >&2\nexit 1\n")
    hook.chmod(0o755)


def gone(remote):
    shutil.rmtree(remote)


def tag_run(*steps, version="0.2.1", commit="master", key=KEY, fault=False,
            meanwhile=None, env=None, by_hand=False):
    """master has two commits, and `other` one that master doesn't have. The
    steps are the remote's. A commit that names none of these is given to the
    script as it is."""
    return {"steps": steps, "version": version, "commit": commit, "key": key,
            "fault": fault, "meanwhile": meanwhile, "env": env or {},
            "by_hand": by_hand}


ON_THIS = "on this commit"
PUSHED = {
    "no tag": tag_run(),
    "lower tags": tag_run(remote_tag("v0.2.0", "master~"),
                          annotated("v0.1.9", "master~")),
    "a higher tag that isn't a version": tag_run(
        remote_tag("v1"), remote_tag("v1.0.0-rc1"), remote_tag("vtest"),
        remote_tag("v09.0.0")),
    "master has moved on": tag_run(commit="master~"),
    "a key with its newline": tag_run(key=KEY + "\n"),
    "a key with more newlines": tag_run(key=KEY + "\n\n\n"),
    "another repository": tag_run(env={"GITHUB_REPOSITORY": "o/fork"}),
}
THERE = {
    ON_THIS: tag_run(remote_tag("v0.2.1")),
    "annotated, on this commit": tag_run(annotated("v0.2.1")),
    "on this commit, and a higher one": tag_run(
        remote_tag("v0.2.1"), remote_tag("v0.3.0")),
}
# What each says, and whether it got as far as ssh.
REFUSED = {
    "on another commit": (
        tag_run(remote_tag("v0.2.1", "master~")), "run all jobs again", False),
    "annotated, on another commit": (
        tag_run(annotated("v0.2.1", "master~")), "run all jobs again", False),
    "on a commit that master doesn't have": (
        tag_run(remote_tag("v0.2.1", "other")), "run all jobs again", False),
    "a higher tag": (
        tag_run(remote_tag("v0.3.0", "master~")), "run all jobs again", False),
    "a higher tag, not on master": (
        tag_run(annotated("v1.0.0", "other")), "run all jobs again", False),
    "ten is higher than nine": (
        tag_run(remote_tag("v0.10.0"), version="0.9.0"),
        "run all jobs again", False),
    **{f"VERSION {version!r}": (
        tag_run(version=version), "VERSION", False)
       for version in ("", "1.2", "v0.2.1", "01.2.3", "0.2.1\n",
                       "0.2.1 --force")},
    **{f"COMMIT {commit!r}": (tag_run(commit=commit), words, False)
       for commit, words in (
           ("", "COMMIT"), ("HEAD", "COMMIT"), ("abbreviated", "COMMIT"),
           ("0" * 40, "git rev-parse failed"))},
    "a commit that master doesn't have": (
        tag_run(commit="other"), "isn't on master", False),
    "no key": (tag_run(key=None), "RELEASE_KEY is empty", False),
    "an empty key": (tag_run(key=""), "RELEASE_KEY is empty", False),
    "a key of newlines": (tag_run(key="\n\n"), "RELEASE_KEY is empty", False),
    "an empty key and nothing else": (
        tag_run(gone, key="", version="", commit=""),
        "RELEASE_KEY is empty", False),
    "the remote refuses": (tag_run(refusing), "git push failed", True),
    "ssh fails": (tag_run(fault=True), "git push failed", True),
    "tagged by another run in between": (
        tag_run(meanwhile=["v0.2.1", "master~"]), "git push failed", True),
    "the remote can't be read": (tag_run(gone), "git ls-remote failed", False),
}
TAG_RUNS = {**PUSHED, **THERE,
            **{name: row[0] for name, row in REFUSED.items()},
            "by hand": tag_run(by_hand=True),
            "by hand, no key": tag_run(by_hand=True, key="")}


def run_tag(where, base, ssh, name):
    """One run of `tag`: what it printed, what ssh got and what the remote
    has afterwards."""
    wanted = TAG_RUNS[name]
    home, bin, temporary = where / "home", where / "bin", where / "tmp"
    for folder in bin, home, temporary:
        folder.mkdir(parents=True)
    (bin / "ssh").symlink_to(ssh)
    for program in "git", "git-receive-pack":
        (bin / program).symlink_to(shutil.which(program))
    repository, remote = where / "repository", where / "remote"
    shutil.copytree(base, repository, symlinks=True)
    SOURCE(repository)
    on_a_branch(commit(message="Aside"))(repository)
    git(where, "clone", "--quiet", "--bare", str(repository), str(remote))
    commits = {name: git(repository, "rev-parse", name)
               for name in ("master", "master~", "other")}
    given = wanted["commit"]
    given = commits.get(given, commits["master"][:12]
                        if given == "abbreviated" else given)
    for step in wanted["steps"]:
        step(remote)
    meanwhile = wanted["meanwhile"]
    if meanwhile:
        meanwhile = [meanwhile[0], commits[meanwhile[1]]]
    (where / "ssh.json").write_text(json.dumps(
        {"fault": wanted["fault"], "meanwhile": meanwhile}))

    def tags():
        if not remote.exists():
            return None
        return dict(line.split() for line in git(
            remote, "for-each-ref", "--format=%(refname:short) "
            "%(objectname)", "refs/tags").splitlines())

    before = tags()
    slug = wanted["env"].get("GITHUB_REPOSITORY", "carby/trlc-gui")
    env = {**environment(home, bin), "TMPDIR": str(temporary),
           "GIT_CEILING_DIRECTORIES": str(where),
           "GIT_CONFIG_COUNT": "1",
           "GIT_CONFIG_KEY_0": f"url.file://{remote}.insteadOf",
           "GIT_CONFIG_VALUE_0": f"https://github.com/{slug}.git",
           "VERSION": wanted["version"], "COMMIT": given,
           "GITHUB_STEP_SUMMARY": str(where / "summary"), **wanted["env"]}
    if wanted["key"] is not None:
        env["RELEASE_KEY"] = wanted["key"]
    command = [str(SCRIPT), "tag"]
    if wanted["by_hand"]:
        env["PYTHONPATH"] = str(SCRIPT.parent)
        command = ["-c", BY_HAND, str(SCRIPT)]
    done = subprocess.run(
        [sys.executable, "-B", *command], cwd=repository, env=env,
        capture_output=True, text=True, timeout=120)

    def read(path):
        return path.read_text() if path.exists() else ""

    return {
        "code": done.returncode, "out": done.stdout, "err": done.stderr,
        "summary": read(where / "summary"),
        "ssh": [json.loads(line)
                for line in read(where / "ssh.log").splitlines()],
        "before": before, "after": tags(), "commits": commits,
        "given": given, "temporary": list(temporary.iterdir()),
        "files": [path for path in where.rglob("*")
                  if path.is_file() and not path.is_symlink()
                  and path.name not in ("ssh.log", "ssh.json")
                  and KEY.splitlines()[1].encode() in path.read_bytes()],
    }


@pytest.fixture(scope="module")
def tagged(tmp_path_factory):
    where = tmp_path_factory.mktemp("tag")
    ssh = where / "ssh"
    ssh.write_text(f"#!{sys.executable} -SI\n{SSH}")
    ssh.chmod(0o755)
    base = where / "base"
    base.mkdir()
    git(base, "init", "--quiet", "--initial-branch=master")
    commit(FILES, "First")(base)
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {
            name: pool.submit(run_tag, where / str(number), base, ssh, name)
            for number, name in enumerate(TAG_RUNS)}
        return {name: future.result() for name, future in futures.items()}


@pytest.mark.parametrize("name", PUSHED)
def test_the_tag_is_pushed_to_the_planned_commit(tagged, name):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    done = tagged[name]
    assert done["code"] == 0, done["err"]
    assert done["after"] == {**done["before"], "v0.2.1": done["given"]}
    sentence = f"Pushed v0.2.1, on commit {done['given']}.\n"
    assert done["out"] == sentence and done["summary"] == sentence


@pytest.mark.parametrize("name", THERE)
def test_a_tag_that_is_there_is_left(tagged, name):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    done = tagged[name]
    assert done["code"] == 0, done["err"]
    assert done["after"] == done["before"] and done["ssh"] == []
    assert done["out"] == (
        f"Nothing to push: v0.2.1 is on commit {done['given']}.\n")


@pytest.mark.parametrize("name", REFUSED)
def test_anything_else_is_a_failure_and_tags_nothing(tagged, name):
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    _, words, pushed = REFUSED[name]
    done = tagged[name]
    assert done["code"] == 1, done["out"]
    assert done["err"].startswith("release: ") and words in done["err"]
    assert done["out"] == "" and done["summary"] == ""
    assert len(done["ssh"]) == pushed
    if name == "tagged by another run in between":
        # Theirs stays: the push isn't forced.
        assert done["after"] == {"v0.2.1": done["commits"]["master~"]}
    else:
        assert done["after"] == done["before"]


def test_ssh_offers_only_this_key_and_only_to_github(tagged):
    # lobster-trace: TRLC_GUI_Process.Version_Override
    [used] = tagged["no tag"]["ssh"]
    options = [
        "-F", "/dev/null", "-i", used["key_file"],
        "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=yes",
        "-o", f"UserKnownHostsFile={used['hosts']}"]
    assert used["args"][:len(options)] == options
    # git's own, after them.
    assert used["args"][len(options):][-2:] == [
        "git@github.com", "git-receive-pack 'carby/trlc-gui.git'"]
    assert used["args"][len(options):-2] in ([], ["-o", "SendEnv=GIT_PROTOCOL"])
    assert used["known"] == HOST_KEY
    [used] = tagged["another repository"]["ssh"]
    assert used["args"][-1] == "git-receive-pack 'o/fork.git'"


@pytest.mark.parametrize("name", [
    "no tag", "a key with its newline", "a key with more newlines"])
def test_the_key_file_is_private_and_ends_with_one_newline(tagged, name):
    # lobster-trace: TRLC_GUI_Process.Version_Override
    [used] = tagged[name]["ssh"]
    assert used["mode"] == 0o600
    assert used["key"] == KEY + "\n"


@pytest.mark.parametrize("name", TAG_RUNS)
def test_the_key_is_neither_printed_nor_left_behind(tagged, name):
    # lobster-trace: TRLC_GUI_Process.Version_Override
    done = tagged[name]
    for line in KEY.splitlines():
        assert line not in done["out"] + done["err"] + done["summary"]
    assert done["temporary"] == [] and done["files"] == []


def test_an_error_of_git_is_shown_without_the_key(tagged):
    # lobster-trace: TRLC_GUI_Process.Version_Override
    err = tagged["ssh fails"]["err"]
    assert "stand-in ssh refuses" in err and "[key]" in err
    assert "the ruleset says no" in tagged["the remote refuses"]["err"]


def test_by_hand_the_push_takes_any_tag(tagged):
    # lobster-exclude: that the key can be tried before a release needs it
    done = tagged["by hand"]
    assert done["code"] == 0, done["err"]
    assert done["after"] == {"vtest": done["given"]}
    done = tagged["by hand, no key"]
    assert done["code"] != 0 and "RELEASE_KEY is empty" in done["err"]
    assert done["ssh"] == [] and done["after"] == {}
