"""scripts/squash-and-push, which takes a working branch to GitHub as one
checked commit (Squash_Before_Push). A mistake in it could push what was
never checked or shown, or overwrite somebody's work.

The script runs in real git repositories, each made for its scenario, with a
local bare repository in GitHub's place and a scripts/check that takes no
time and does what the scenario asks of it. It has a HOME and git settings of
its own, so the user's aren't used. The scenarios are functions, all run side
by side, and the tests only look at what they gave. Every run also notes the
working branch, its files and the lists of branches, tags and worktrees
before and after.
"""

import os
import shutil
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "squash-and-push"
MESSAGE = "Add a thing\n\nBecause it was missing."
OTHER = "Add another thing\n\nIt was missing too."

# It notes what it was started in, then does what the scenario left for it.
CHECK = """#!/bin/sh
git rev-parse HEAD >>"$NOTES/checked"
echo "$*" >>"$NOTES/arguments"
pwd >>"$NOTES/folders"
git status --porcelain >>"$NOTES/dirty"
env | grep '^GIT_' >>"$NOTES/env"
if [ -f "$NOTES/during" ]; then sh "$NOTES/during" >&2 || exit 9; fi
exit "$(cat "$NOTES/status" 2>/dev/null || echo 0)"
"""
HOOK = """#!/bin/sh
echo "$(basename "$0") $(pwd)" >>"$NOTES/hooks"
"""


def executable(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755)
    return path


class World:
    """A scenario's repository, the one in GitHub's place, and its runs."""

    def __init__(self, where, template):
        shutil.copytree(template, where, symlinks=True)
        self.where = where
        self.repo = where / "repo"
        self.origin = where / "origin.git"
        self.notes = where / "notes"
        self.tmp = where / "tmp"
        self.config = where / "home" / "gitconfig"
        self.env = {
            "PATH": os.environ["PATH"], "HOME": str(where / "home"),
            "TMPDIR": str(self.tmp), "NOTES": str(self.notes),
            "GIT_CONFIG_GLOBAL": str(self.config), "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "A", "GIT_AUTHOR_EMAIL": "a@example.org",
            "GIT_COMMITTER_NAME": "A",
            "GIT_COMMITTER_EMAIL": "a@example.org"}
        self.git("remote", "set-url", "origin", str(self.origin))
        self.runs = []
        self.kept = {}

    def git(self, *arguments, at=None):
        done = subprocess.run(
            ["git", *arguments], cwd=at or self.repo, env=self.env,
            capture_output=True, text=True, check=True)
        return done.stdout.rstrip("\n")

    def commit(self, name, text, message="Work", at=None):
        at = at or self.repo
        (at / name).write_text(text)
        self.git("add", "--all", at=at)
        self.git("commit", "--quiet", "-m", message, at=at)
        return self.git("rev-parse", "HEAD", at=at)

    def someone(self, branch, start="master"):
        """A commit on the branch on GitHub, made somewhere else."""
        clone = self.where / "someone"
        if not clone.exists():
            self.git("clone", "--quiet", str(self.origin), str(clone))
        self.git("fetch", "--quiet", "origin", at=clone)
        self.git("switch", "--quiet", "--force-create", branch,
                 f"origin/{start}", at=clone)
        made = self.commit(f"{branch}-theirs", "theirs\n", at=clone)
        self.git("push", "--quiet", "--force", "origin", branch, at=clone)
        return made

    def during(self, *arguments, at=None):
        """What the checks do, beside passing."""
        command = " ".join(f"'{argument}'" for argument in arguments)
        (self.notes / "during").write_text(
            f"cd '{at or self.repo}' && {command}\n")

    def lines(self, name):
        path = self.notes / name
        return path.read_text().splitlines() if path.exists() else []

    def bare(self, *arguments, at=None):
        return self.git(f"--git-dir={at or self.origin}", *arguments)

    def on_github(self, ref="refs/heads/feature", at=None):
        found = self.bare("for-each-ref", "--format=%(objectname)", ref, at=at)
        return found or None

    def noted(self, name, branch="feature"):
        try:
            return self.git("config", "--get", f"branch.{branch}.squash{name}")
        except subprocess.CalledProcessError:
            return None

    def state(self, repo):
        """What the command has to leave as it was."""
        files = {str(path.relative_to(repo)): path.read_bytes()
                 for path in repo.rglob("*")
                 if path.is_file() and ".git" not in path.parts}
        return (files, (repo / ".git").is_file() or self.git(
            "ls-files", "--stage", at=repo), self.git(
            "status", "--porcelain", "--untracked-files=all", at=repo),
            self.git("rev-parse", "--symbolic-full-name", "HEAD", at=repo),
            self.git("rev-parse", "HEAD", at=repo),
            self.git("for-each-ref", "refs/heads", "refs/tags",
                     "refs/stash", at=repo),
            self.git("worktree", "list", "--porcelain", at=repo))

    def start(self, *arguments, at=None, env=None):
        at = at or self.repo
        before = self.state(at)
        process = subprocess.Popen(
            [sys.executable, "-B", str(SCRIPT), *arguments], cwd=at,
            env={**self.env, **(env or {})}, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return process, at, before

    def finish(self, started, input=""):
        process, at, before = started
        out, err = process.communicate(input, timeout=60)
        done = {"code": process.returncode, "out": out, "err": err,
                "changed": self.state(at) != before,
                "left": os.listdir(self.tmp),
                "checked": len(self.lines("checked")),
                "github": self.on_github()}
        self.runs.append(done)
        return done

    def run(self, *arguments, input="", **options):
        return self.finish(self.start(*arguments, **options), input)

    def push(self, message=MESSAGE, *arguments, **options):
        return self.run("-F", "-", *arguments, input=message, **options)

    def made(self, commit):
        """The message, parents and content of a commit on GitHub."""
        raw = self.bare("cat-file", "commit", commit)
        header, _, message = raw.partition("\n\n")
        lines = header.split("\n")
        return (message,
                [line[7:] for line in lines if line.startswith("parent ")],
                lines[0].removeprefix("tree "))


def template(where):
    """A repository with a branch of two commits, and GitHub's stand-in."""
    env = {"PATH": os.environ["PATH"], "HOME": str(where / "home"),
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "A", "GIT_AUTHOR_EMAIL": "a@example.org",
           "GIT_COMMITTER_NAME": "A", "GIT_COMMITTER_EMAIL": "a@example.org"}

    def git(*arguments, at=where / "repo"):
        subprocess.run(["git", *arguments], cwd=at, env=env, check=True,
                       capture_output=True)

    for name in "home", "notes", "tmp", "repo":
        (where / name).mkdir(parents=True)
    (where / "home" / "gitconfig").write_text("")
    git("init", "--quiet", "--bare", "--initial-branch=master",
        str(where / "origin.git"), at=where)
    git("init", "--quiet", "--initial-branch=master")
    executable(where / "repo" / "scripts" / "check", CHECK)
    (where / "repo" / "file").write_text("one\n")
    (where / "repo" / ".gitignore").write_text("ignored\n")
    git("add", "--all")
    git("commit", "--quiet", "-m", "First")
    git("remote", "add", "origin", str(where / "origin.git"))
    git("push", "--quiet", "--set-upstream", "origin", "master")
    git("switch", "--quiet", "--create", "feature")
    for name, text in ("file", "two\n"), ("new", "new\n"):
        (where / "repo" / name).write_text(text)
        git("add", "--all")
        git("commit", "--quiet", "-m", f"Work on {name}")


SCENARIOS = {}


def scenario(function):
    SCENARIOS[function.__name__] = function
    return function


@scenario
def pushed(world):
    (world.repo / "ignored").write_text("not counted\n")
    world.kept["master"] = world.git("rev-parse", "master")
    world.kept["tree"] = world.git("rev-parse", "HEAD^{tree}")
    world.kept["first"] = world.push()
    world.kept["noted"] = world.noted("Pushed"), world.noted("Shown")
    world.kept["again"] = world.run()
    world.commit("more", "more\n")
    world.kept["more"] = world.push(OTHER)


@scenario
def failed_check(world):
    (world.notes / "status").write_text("1")
    world.kept["failed"] = world.push()
    (world.notes / "status").write_text("2")
    world.kept["lacking"] = world.run()
    (world.notes / "status").write_text("0")
    world.kept["passed"] = world.run()


@scenario
def no_check_script(world):
    world.git("rm", "--quiet", "scripts/check")
    world.git("commit", "--quiet", "-m", "No check")
    world.kept["run"] = world.push()


@scenario
def conflict(world):
    world.git("switch", "--quiet", "master")
    world.commit("file", "another\n")
    world.git("push", "--quiet", "origin", "master")
    world.git("switch", "--quiet", "feature")
    world.kept["run"] = world.push()


@scenario
def no_change(world):
    world.git("revert", "--no-edit", "master..HEAD")
    world.kept["run"] = world.push()


@scenario
def uncommitted(world):
    repo = world.repo
    (repo / "file").write_text("modified\n")
    world.kept["modified"] = world.push()
    world.git("add", "file")
    world.kept["staged"] = world.push()
    world.git("reset", "--quiet", "--hard")
    (repo / "untracked").write_text("x\n")
    world.kept["untracked"] = world.push()
    world.git("config", "status.showUntrackedFiles", "no")
    world.kept["hidden"] = world.push()


@scenario
def not_a_branch(world):
    world.git("switch", "--quiet", "master")
    world.kept["master"] = world.push()
    world.git("switch", "--quiet", "--detach", "feature")
    world.kept["detached"] = world.push()


BAD = {
    "one line": "Add a thing",
    "no empty line": "Add a thing\nBecause.",
    "a title of two lines": "Add a\nthing\n\nBecause.",
    "no title": "\n\nBecause.",
    "empty": "",
    "only trailers": "T\n\nCo-Authored-By: B <b@example.org>\nRelease: patch",
    "skip ci": "T [skip ci]\n\nBecause.",
    "skip-checks": "T\n\nBecause.\n\nskip-checks: true",
    "a wrong Release line": "T\n\nBecause.\n\nrelease: minor",
    "two Release lines": "T\n\nB.\n\nRelease: minor\nRelease: patch",
    "a NUL": "T\n\nBecause\0.",
}


@scenario
def bad_messages(world):
    for name, message in BAD.items():
        world.kept[name] = world.push(message)
    (world.where / "latin").write_bytes(b"T\n\nB\xe4.")
    world.kept["not UTF-8"] = world.run("-F", str(world.where / "latin"))
    world.kept["noted"] = world.noted("Message")


@scenario
def messages(world):
    def shown(name, run):
        """The message of the commit that the run pushed, and then another
        change, so that the next run makes a commit."""
        world.kept[name] = run, run["github"] and world.made(run["github"])[0]
        world.commit(f"after {name}", "x\n")

    (world.where / "message").write_text("- From a file\n\n# Kept  \n\tToo")
    # Relative to the caller's folder, not the top of the checkout.
    shown("file", world.run("-F", "../../message",
                            at=world.repo / "scripts"))
    shown("remembered", world.run())
    shown("input", world.push("Input\r\n\r\nWith CRLF,\rand CR.\r\n\r\n\r\n"))
    shown("over the remembered", world.push(OTHER))
    world.git("branch", "--move", "renamed")
    world.kept["renamed"] = world.run(), world.on_github(
        "refs/heads/renamed")
    world.git("switch", "--quiet", "master")
    world.commit("on-master", "m\n")
    world.git("push", "--quiet", "origin", "master")
    world.git("switch", "--quiet", "renamed")
    world.git("rebase", "--quiet", "master")
    world.kept["rebased"] = world.run(), world.on_github(
        "refs/heads/renamed")
    # The same name again: nothing is remembered, and GitHub has a commit
    # that the new branch doesn't know.
    world.git("switch", "--quiet", "master")
    world.git("branch", "--delete", "--force", "renamed")
    world.git("switch", "--quiet", "--create", "renamed")
    world.commit("anew", "a\n", "The only commit\n\nIts description.")
    world.kept["made again"] = world.run()
    world.git("switch", "--quiet", "--create", "single")
    world.kept["the only commit"] = world.run(), world.on_github(
        "refs/heads/single")
    world.commit("second", "b\n")
    world.git("switch", "--quiet", "--create", "two")
    world.git("config", "--remove-section", "branch.single")
    world.kept["none"] = world.run()


@scenario
def shown_then_pushed(world):
    # git gives a CR back as a line's end, which is another message.
    world.kept["shown"] = world.push(MESSAGE + "\rMore.", "--no-push")
    world.kept["commit"] = world.noted("Passed")
    world.kept["pushed"] = world.run()
    world.kept["after"] = world.noted("Shown")


@scenario
def shown_then_the_branch_changed(world):
    world.push(MESSAGE, "--no-push")
    world.commit("more", "more\n")
    world.kept["stopped"] = world.run()
    world.kept["shown again"] = world.run("--no-push")
    world.kept["pushed"] = world.run()


@scenario
def shown_then_the_message_changed(world):
    world.push(MESSAGE, "--no-push")
    world.kept["stopped"] = world.push(OTHER)
    world.kept["pushed"] = world.run()


@scenario
def shown_then_another_message_failed(world):
    world.push(MESSAGE, "--no-push")
    (world.notes / "status").write_text("1")
    world.push(OTHER, "--no-push")
    (world.notes / "status").write_text("0")
    world.kept["stopped"] = world.run()


@scenario
def the_first_to_show_failed(world):
    (world.notes / "status").write_text("1")
    world.push(MESSAGE, "--no-push")
    (world.notes / "status").write_text("0")
    world.kept["stopped"] = world.run()


@scenario
def the_first_to_show_had_a_bad_message(world):
    world.push("No description", "--no-push")
    world.kept["stopped"] = world.push()


@scenario
def master_gains_a_change_of_the_branch(world):
    """So the content is the same, on another parent."""
    world.push(MESSAGE, "--no-push")
    world.git("push", "--quiet", "origin", "feature~1:refs/heads/master")
    world.kept["run"] = world.run()


@scenario
def shown_then_master_moved(world):
    world.kept["old master"] = world.git("rev-parse", "master")
    world.push(MESSAGE, "--no-push")
    world.kept["first"] = world.noted("Passed")
    world.kept["master"] = world.someone("master")
    world.kept["pushed"] = world.run()


@scenario
def master_moves_during_the_checks(world):
    world.someone("aside")
    world.during("git", "push", "--quiet", "origin",
                 "origin/aside:refs/heads/master", at=world.where / "someone")
    world.git("fetch", "--quiet", "origin", at=world.where / "someone")
    world.kept["run"] = world.push()


@scenario
def branch_appears_during_the_checks(world):
    world.kept["theirs"] = world.someone("aside")
    world.during("git", "push", "--quiet", "origin",
                 "origin/aside:refs/heads/feature", at=world.where / "someone")
    world.kept["run"] = world.push()


@scenario
def branch_moves_during_the_checks(world):
    world.git("push", "--quiet", "origin", "feature~1:refs/heads/feature")
    world.kept["theirs"] = world.someone("aside")
    # Forward from what was seen is refused too, as is anything else.
    world.during("git", "push", "--quiet", "--force", "origin",
                 "origin/aside:refs/heads/feature", at=world.where / "someone")
    world.kept["run"] = world.push()


@scenario
def someone_elses_commit(world):
    world.git("push", "--quiet", "origin", "feature")
    world.kept["theirs"] = world.someone("feature", "feature")
    world.kept["unknown here"] = world.push()
    world.git("fetch", "--quiet", "origin")
    world.kept["fetched"] = world.push()
    world.git("merge", "--quiet", "--no-edit", world.kept["theirs"])
    world.kept["merged"] = world.push()


@scenario
def an_older_commit_of_the_branch(world):
    world.git("push", "--quiet", "origin", "feature~1:refs/heads/feature")
    world.kept["run"] = world.push()


@scenario
def killed_right_after_the_push(world):
    pid = world.notes / "pid"
    hook = executable(world.origin / "hooks" / "post-receive",
                      f"#!/bin/sh\nkill -9 \"$(cat '{pid}')\"\n")
    started = world.start("-F", "-")
    pid.write_text(str(started[0].pid))
    world.kept["killed"] = world.finish(started, MESSAGE)
    hook.unlink()
    world.kept["noted"] = world.noted("Pushed")
    # A new commit passes, but isn't pushed, and takes its place.
    world.commit("more", "more\n")
    world.during("git", "push", "--quiet", "origin",
                 "origin/aside:refs/heads/master", at=world.where / "someone")
    world.someone("aside")
    world.git("fetch", "--quiet", "origin", at=world.where / "someone")
    world.kept["master moved"] = world.run()
    (world.notes / "during").unlink()
    world.kept["run"] = world.run()


@scenario
def the_callers_git_variables(world):
    other = world.where / "other"
    world.git("init", "--quiet", str(other))
    world.kept["run"] = world.push(env={
        "GIT_DIR": str(other / ".git"), "GIT_WORK_TREE": str(other),
        "GIT_INDEX_FILE": str(other / "index"),
        "GIT_OBJECT_DIRECTORY": str(other / ".git" / "objects"),
        "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "remote.pushDefault",
        "GIT_CONFIG_VALUE_0": "nowhere"})


@scenario
def hooks(world):
    for folder, names in (
            ("global", ["post-checkout", "reference-transaction", "pre-push"]),
            ("template/hooks", ["post-checkout", "reference-transaction"])):
        for name in names:
            executable(world.where / folder / name, HOOK)
    world.config.write_text(
        f"[core]\n\thooksPath = {world.where / 'global'}\n"
        f"[init]\n\ttemplateDir = {world.where / 'template'}\n")
    world.kept["run"] = world.push()


@scenario
def hooks_of_the_template(world):
    executable(world.where / "template" / "hooks" / "post-checkout", HOOK)
    world.config.write_text(
        f"[init]\n\ttemplateDir = {world.where / 'template'}\n")
    # In the clone.
    (world.notes / "during").write_text("git checkout --quiet --detach\n")
    world.kept["run"] = world.push()


@scenario
def settings_and_refs_that_mislead(world):
    # Without the flag, git would take the branch for one of another history.
    world.git("replace", "--graft", "HEAD")
    # ls-remote finds it too when asked for the branch.
    world.someone("aside")
    world.git("push", "--quiet", "origin", "origin/master:refs/heads/x")
    world.bare("update-ref", "refs/heads/a/refs/heads/feature",
               "refs/heads/aside")
    world.config.write_text(
        "[core]\n\tautocrlf = true\n"
        "[branch \"feature\"]\n\tsquashMessage = \"T\\n\\nNot from here.\"\n")
    world.kept["no message"] = world.run()
    world.kept["run"] = world.push()


@scenario
def a_shallow_clone(world):
    shallow = world.where / "shallow"
    world.git("push", "--quiet", "origin", "feature:refs/heads/own")
    world.git("clone", "--quiet", "--depth=1", "--no-single-branch",
              f"file://{world.origin}", str(shallow))
    world.git("switch", "--quiet", "own", at=shallow)
    world.kept["run"] = world.push(at=shallow)


@scenario
def a_hook_that_refuses_the_push(world):
    executable(world.repo / ".git" / "hooks" / "pre-push",
               "#!/bin/sh\necho 'not today' >&2\nexit 1\n")
    world.kept["run"] = world.push()


@scenario
def follow_tags(world):
    world.config.write_text("[push]\n\tfollowTags = true\n")
    world.git("tag", "--annotate", "-m", "A tag", "v1", "master")
    world.kept["run"] = world.push()


@scenario
def another_address_to_push_to(world):
    push = world.where / "push.git"
    world.git("clone", "--quiet", "--bare", str(world.origin), str(push))
    world.git("remote", "set-url", "--push", "origin", str(push))
    world.git("push", "--quiet", "origin", "feature")
    theirs = world.commit("theirs", "t\n")
    world.git("push", "--quiet", "origin", "feature")
    world.git("reset", "--quiet", "--hard", "HEAD~1")
    world.kept["theirs there"] = world.push()
    world.bare("update-ref", "refs/heads/feature", f"{theirs}~1", at=push)
    world.kept["run"] = world.push()
    world.kept["there"] = world.on_github(at=push)
    world.git("remote", "set-url", "--add", "--push", "origin",
              str(world.origin))
    world.kept["two"] = world.push()


@scenario
def a_fork(world):
    for name in "fork", "own":
        path = world.where / f"{name}.git"
        world.git("init", "--quiet", "--bare", str(path))
        world.git("remote", "add", name, str(path))
    # Where the branch is pulled from is no place to push to.
    world.git("config", "branch.feature.remote", "own")
    world.kept["without"] = world.push()
    world.git("config", "remote.pushDefault", "fork")
    world.push()
    world.kept["default"] = world.on_github(at=world.where / "fork.git")
    world.git("config", "branch.feature.pushRemote", "own")
    world.push()
    world.kept["own"] = world.on_github(at=world.where / "own.git")


@scenario
def no_remote(world):
    world.git("config", "--unset", "branch.master.remote")
    world.kept["run"] = world.push()


@scenario
def a_password_in_the_address(world):
    ssh = executable(world.where / "ssh",
                     '#!/bin/sh\nfor last; do :; done\nexec sh -c "$last"\n')
    world.env |= {"GIT_SSH_COMMAND": str(ssh), "GIT_SSH_VARIANT": "simple"}
    world.git("remote", "set-url", "origin",
              f"ssh://user:secret@host{world.origin}")
    world.kept["run"] = world.push()
    world.git("remote", "set-url", "--push", "origin",
              f"ssh://user:secret@host{world.where}/nowhere")
    world.kept["failing"] = world.push()


@scenario
def a_linked_worktree(world):
    world.git("switch", "--quiet", "master")
    linked = world.where / "linked"
    world.git("worktree", "add", "--quiet", str(linked), "feature")
    world.kept["run"] = world.push(at=linked)


@scenario
def wrong_use(world):
    world.kept["option"] = world.run("--force")
    world.kept["no file"] = world.run("-F", "nowhere")
    old = world.where / "old"
    executable(old / "git", "#!/bin/sh\necho git version 2.37.9\n")
    world.kept["old git"] = world.run(
        env={"PATH": f"{old}:{os.environ['PATH']}"})


def signalled(number, child):
    """A run that gets the signal while its checks run."""
    def step(world):
        started_file = world.notes / "started"
        (world.notes / "during").write_text(
            f"sh -c '{child}' &\n"
            f"echo $! >\"$NOTES/child\"\ntouch \"$NOTES/started\"\nwait\n")
        started = world.start("-F", "-")
        started[0].stdin.write(MESSAGE)
        started[0].stdin.close()
        started[0].stdin = None
        until = time.monotonic() + 30
        while not started_file.exists() and time.monotonic() < until:
            time.sleep(0.01)
        # Long enough for a child to set its trap.
        time.sleep(0.2)
        started[0].send_signal(number)
        # Looked at as soon as the script is gone: the output's pipes would
        # stay open for as long as a child that was left behind.
        started[0].wait(timeout=60)
        child_pid = int((world.notes / "child").read_text())
        try:
            state = Path(f"/proc/{child_pid}/stat").read_text()
            world.kept["alive"] = state.rsplit(")", 1)[1].split()[0] != "Z"
        except FileNotFoundError:
            world.kept["alive"] = False
        world.kept["run"] = world.finish(started, None)
    return step


SIGNALLED = {
    "interrupted": signalled(signal.SIGINT, "exec sleep 30"),
    "quit": signalled(signal.SIGQUIT, "exec sleep 30"),
    "terminated": signalled(signal.SIGTERM, "exec sleep 30"),
    "hung_up": signalled(signal.SIGHUP, "exec sleep 30"),
    "a_check_that_ignores_it": signalled(
        signal.SIGTERM, 'trap "" TERM; exec sleep 30'),
}
SCENARIOS |= SIGNALLED


class Worlds(dict):
    """A scenario that broke off fails only the tests that look at it."""

    def __getitem__(self, name):
        return super().__getitem__(name).result()


@pytest.fixture(scope="module")
def worlds(tmp_path_factory):
    where = tmp_path_factory.mktemp("squash")
    template(where / "template")

    def play(name):
        world = World(where / name, where / "template")
        SCENARIOS[name](world)
        return world

    # Under nohup it is ignored, which the scripts would inherit.
    hang_up = signal.signal(signal.SIGHUP, signal.SIG_DFL)
    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            return Worlds({name: pool.submit(play, name)
                           for name in SCENARIOS})
    finally:
        signal.signal(signal.SIGHUP, hang_up)


def stopped(run, words, status=1):
    assert run["code"] == status, (run["out"], run["err"])
    assert words in run["err"], run["err"]
    assert "Traceback" not in run["err"]


def done(run):
    assert run["code"] == 0, (run["out"], run["err"])


@pytest.mark.parametrize("name", SCENARIOS)
def test_the_checkout_is_left_as_it_was(worlds, name):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    world = worlds[name]
    assert world.runs
    for run in world.runs:
        assert not run["changed"]
        assert run["left"] == []
        assert "Traceback" not in run["err"]
    assert world.lines("dirty") == []


def test_one_checked_commit_on_master_is_pushed(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    world = worlds["pushed"]
    run = world.kept["first"]
    done(run)
    commit = run["github"]
    assert world.made(commit) == (
        MESSAGE, [world.kept["master"]], world.kept["tree"])
    assert world.lines("checked")[0] == commit
    assert world.kept["noted"] == (commit, None)
    # Checked outside the checkout.
    assert str(world.tmp) in world.lines("folders")[0]
    for words in (MESSAGE.split("\n")[2], "2 files changed",
                  str(world.origin), "open a pull request",
                  "`gh pr create --fill` can't"):
        assert words in run["out"]


def test_what_is_pushed_already_is_left(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    world = worlds["pushed"]
    again = world.kept["again"]
    done(again)
    assert "already" in again["out"]
    assert again["github"] == world.kept["first"]["github"]
    assert again["checked"] == 1


def test_a_commit_of_its_own_is_replaced(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    world = worlds["pushed"]
    more = world.kept["more"]
    done(more)
    assert more["github"] != world.kept["first"]["github"]
    assert more["checked"] == 2
    assert world.made(more["github"])[1] == [world.kept["master"]]


def test_a_failed_check_pushes_nothing_and_keeps_the_message(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    kept = worlds["failed_check"].kept
    stopped(kept["failed"], "didn't pass")
    stopped(kept["lacking"], "machine lacks", status=2)
    # Status 2 is also what a failed comparison gives.
    assert "compare the commit with master" in kept["lacking"]["err"]
    assert kept["lacking"]["github"] is None
    done(kept["passed"])
    assert kept["passed"]["checked"] == 3


def test_the_checks_compare_with_the_master_it_was_squashed_on(worlds):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    world = worlds["pushed"]
    [parent] = world.made(world.kept["more"]["github"])[1]
    assert parent == world.kept["master"]
    assert world.lines("arguments") == [f"--since {parent}"] * 2


def test_after_master_moved_the_checks_compare_with_the_new_tip(worlds):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    world = worlds["shown_then_master_moved"]
    [parent] = world.made(world.kept["pushed"]["github"])[1]
    assert parent != world.kept["old master"]
    assert world.lines("arguments") == [
        f"--since {world.kept['old master']}", f"--since {parent}"]


@pytest.mark.parametrize("name, words", [
    ("no_check_script", "can't be run"),
    ("conflict", "conflicts with master in:\n  file\n"),
    ("no_change", "changes nothing"),
    ("no_remote", "branch.master.remote"),
    ("a_shallow_clone", "--unshallow"),
    ("a_hook_that_refuses_the_push", "push failed"),
    ("master_moves_during_the_checks", "master has moved"),
])
def test_what_stops_it_pushes_nothing(worlds, name, words):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    run = worlds[name].kept["run"]
    stopped(run, words)
    assert run["github"] is None


@pytest.mark.parametrize("name", ["modified", "staged", "untracked", "hidden"])
def test_uncommitted_files_stop_it(worlds, name):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    run = worlds["uncommitted"].kept[name]
    stopped(run, "uncommitted")
    assert run["github"] is None and run["checked"] == 0


@pytest.mark.parametrize("name", ["master", "detached"])
def test_it_takes_a_branch_other_than_master(worlds, name):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    run = worlds["not_a_branch"].kept[name]
    stopped(run, "Switch to the branch")
    assert run["github"] is None


@pytest.mark.parametrize("name", [*BAD, "not UTF-8"])
def test_a_message_that_the_gate_would_refuse(worlds, name):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    kept = worlds["bad_messages"].kept
    stopped(kept[name], "-F <file>")
    assert kept[name]["github"] is None and kept[name]["checked"] == 0
    assert kept["noted"] is None


@pytest.mark.parametrize("name, message", [
    ("file", "- From a file\n\n# Kept  \n\tToo"),
    ("remembered", "- From a file\n\n# Kept  \n\tToo"),
    ("input", "Input\n\nWith CRLF,\nand CR."),
    ("over the remembered", OTHER),
])
def test_where_the_message_comes_from(worlds, name, message):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    run, found = worlds["messages"].kept[name]
    done(run)
    assert found == message


def test_the_message_follows_the_branch(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    world = worlds["messages"]
    for name in "renamed", "rebased":
        run, commit = world.kept[name]
        done(run)
        assert world.made(commit)[0] == OTHER
    assert world.kept["renamed"][1] != world.kept["rebased"][1]


def test_a_branch_made_again_has_no_message_and_no_claim(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    world = worlds["messages"]
    # The commit of the branch that was deleted isn't taken for this one's.
    stopped(world.kept["made again"], "would be lost")
    run, commit = world.kept["the only commit"]
    stopped(world.kept["none"], "no message")
    done(run)
    assert world.made(commit)[0] == "The only commit\n\nIts description."


def test_no_push_keeps_the_commit_and_the_next_run_pushes_it(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    kept = worlds["shown_then_pushed"].kept
    done(kept["shown"])
    assert kept["shown"]["github"] is None
    assert f"git show {kept['commit']}" in kept["shown"]["out"]
    done(kept["pushed"])
    assert kept["pushed"]["github"] == kept["commit"]
    assert kept["pushed"]["checked"] == 1
    assert kept["after"] is None


@pytest.mark.parametrize("name", [
    "shown_then_the_branch_changed", "shown_then_the_message_changed",
    "shown_then_another_message_failed", "the_first_to_show_failed",
    "the_first_to_show_had_a_bad_message"])
def test_what_was_not_shown_is_not_pushed(worlds, name):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    run = worlds[name].kept["stopped"]
    stopped(run, "--no-push first")
    assert run["github"] is None


def test_after_a_stop_it_can_be_shown_again_or_taken_back(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    changed = worlds["shown_then_the_branch_changed"].kept
    done(changed["shown again"])
    done(changed["pushed"])
    assert changed["pushed"]["checked"] == 2
    # The message that was refused wasn't noted, so the shown one stands.
    world = worlds["shown_then_the_message_changed"]
    run = world.kept["pushed"]
    done(run)
    assert world.made(run["github"])[0] == MESSAGE


def test_the_same_content_on_another_parent_is_checked_anew(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    run = worlds["master_gains_a_change_of_the_branch"].kept["run"]
    done(run)
    assert run["checked"] == 2


def test_misleading_settings_and_refs_change_nothing(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    kept = worlds["settings_and_refs_that_mislead"].kept
    stopped(kept["no message"], "no message")
    done(kept["run"])


def test_a_moved_master_is_checked_anew(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    world = worlds["shown_then_master_moved"]
    run = world.kept["pushed"]
    done(run)
    assert run["checked"] == 2 and run["github"] != world.kept["first"]
    assert world.made(run["github"])[1] == [world.kept["master"]]


@pytest.mark.parametrize("name", [
    "branch_appears_during_the_checks", "branch_moves_during_the_checks"])
def test_a_push_during_the_checks_is_not_overwritten(worlds, name):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    kept = worlds[name].kept
    stopped(kept["run"], "push failed")
    assert kept["run"]["github"] == kept["theirs"]


@pytest.mark.parametrize("name", ["unknown here", "fetched"])
def test_someone_elses_commit_stays(worlds, name):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    kept = worlds["someone_elses_commit"].kept
    stopped(kept[name], f"git merge {kept['theirs']}")
    assert kept[name]["github"] == kept["theirs"]
    assert kept[name]["checked"] == 0
    done(kept["merged"])
    assert kept["merged"]["github"] != kept["theirs"]


def test_an_older_commit_of_the_branch_is_replaced(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    done(worlds["an_older_commit_of_the_branch"].kept["run"])


def test_killed_after_the_push_it_knows_its_commit_again(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    kept = worlds["killed_right_after_the_push"].kept
    assert kept["killed"]["code"] == -signal.SIGKILL
    assert kept["noted"] is None
    stopped(kept["master moved"], "master has moved")
    done(kept["run"])
    assert kept["run"]["github"] != kept["killed"]["github"]


def test_the_callers_git_variables_change_nothing(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    world = worlds["the_callers_git_variables"]
    done(world.kept["run"])
    assert world.kept["run"]["github"] is not None
    assert not [line for line in world.lines("env")
                if line.startswith(("GIT_DIR=", "GIT_WORK_TREE=",
                                    "GIT_INDEX_FILE=", "GIT_CONFIG_COUNT="))]


def test_no_hooks_run_in_the_clone(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    world = worlds["hooks"]
    done(world.kept["run"])
    hooks = world.lines("hooks")
    # The user's own run in the repository, as usual.
    assert f"pre-push {world.repo}" in hooks
    assert not [line for line in hooks if str(world.tmp) in line]
    world = worlds["hooks_of_the_template"]
    done(world.kept["run"])
    assert world.lines("hooks") == []


def test_the_commit_is_pushed_alone(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    world = worlds["follow_tags"]
    done(world.kept["run"])
    assert world.on_github("refs/tags") is None


def test_the_address_that_is_pushed_to_is_the_one_looked_at(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    kept = worlds["another_address_to_push_to"].kept
    stopped(kept["theirs there"], "would be lost")
    done(kept["run"])
    assert kept["there"] is not None
    # The address to fetch from is as it was.
    assert kept["run"]["github"] != kept["there"]
    stopped(kept["two"], "several addresses")


def test_from_a_fork_the_branch_goes_where_git_pushes_it(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    kept = worlds["a_fork"].kept
    done(kept["without"])
    assert kept["without"]["github"] is not None
    assert kept["default"] == kept["own"] == kept["without"]["github"]


def test_no_password_is_shown(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    kept = worlds["a_password_in_the_address"].kept
    done(kept["run"])
    assert f"origin: ssh://host{worlds['a_password_in_the_address'].origin}" \
        in kept["run"]["out"]
    stopped(kept["failing"], "ssh://host/")
    for run in kept.values():
        assert "secret" not in run["out"] + run["err"]


def test_it_works_in_a_linked_worktree(worlds):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    run = worlds["a_linked_worktree"].kept["run"]
    done(run)
    assert run["github"] is not None


@pytest.mark.parametrize("name, words", [
    ("option", "unrecognized arguments"),
    ("no file", "can't read nowhere"),
    ("old git", "git 2.38 or newer"),
])
def test_wrong_use_and_an_old_git(worlds, name, words):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    stopped(worlds["wrong_use"].kept[name], words, status=2)


@pytest.mark.parametrize("name", SIGNALLED)
def test_a_signal_ends_the_checks_and_removes_the_clone(worlds, name):
    # lobster-trace: TRLC_GUI_Process.Squash_Before_Push
    kept = worlds[name].kept
    stopped(kept["run"], "interrupted")
    assert kept["run"]["github"] is None and kept["run"]["left"] == []
    assert not kept["alive"]
