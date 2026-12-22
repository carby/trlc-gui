"""The rule for updating master from the remote's (Update_From_Remote):
.githooks/ci-upstream, which the hooks and scripts/merge ask. A mistake in it
would be silent, letting unchecked commits into master.

Each case builds a small repository in a temporary directory and sets the
remote-tracking branch by hand, so there is no remote, clone or network.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

HELPER = Path(__file__).resolve().parent.parent / ".githooks" / "ci-upstream"
TRACKING = "refs/remotes/origin/master"


def environment():
    """Without git's variables, which the merge gate's hooks export, and
    without the machine's configuration."""
    env = {name: value for name, value in os.environ.items()
           if not name.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="A", GIT_AUTHOR_EMAIL="a@example.invalid",
               GIT_COMMITTER_NAME="A", GIT_COMMITTER_EMAIL="a@example.invalid")
    return env


class Repository:
    """master at one commit, tracking origin's master at the same one."""

    def __init__(self, where):
        self.where = where
        self.git("init", "--quiet", "--initial-branch=master")
        self.git("config", "remote.origin.url", "unused")
        self.git("config", "remote.origin.fetch",
                 "+refs/heads/*:refs/remotes/origin/*")
        self.git("config", "branch.master.remote", "origin")
        self.git("config", "branch.master.merge", "refs/heads/master")
        self.tree = self.git("write-tree")
        self.base = self.commit("base")
        self.ref("refs/heads/master", self.base)
        self.ref(TRACKING, self.base)

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.where, env=environment(), check=True,
            capture_output=True, text=True).stdout.strip()

    def commit(self, subject, *parents):
        options = [word for parent in parents for word in ("-p", parent)]
        return self.git("commit-tree", self.tree, "-m", subject, *options)

    def merge(self, onto):
        """A merge commit on onto, of a branch with one commit."""
        side = self.commit("on a branch", onto)
        return self.commit("Merge branch", onto, side)

    def ref(self, name, commit):
        self.git("update-ref", name, commit)

    def ask(self, *args, env=()):
        return subprocess.run(
            [str(HELPER), *args], cwd=self.where,
            env={**environment(), **dict(env)},
            capture_output=True, text=True, timeout=30)


@pytest.fixture
def repo(tmp_path):
    return Repository(tmp_path)


def answer(done):
    return done.returncode, done.stdout, done.stderr


def behind(repo):
    """Puts the remote's master two merges ahead and returns its tip."""
    tip = repo.merge(repo.merge(repo.base))
    repo.ref(TRACKING, tip)
    return tip


def test_the_helper_is_executable():
    # lobster-trace: TRLC_GUI_Process.Update_From_Remote
    assert os.access(HELPER, os.X_OK)


def test_behind_by_merges_can_be_updated(repo):
    # lobster-trace: TRLC_GUI_Process.Update_From_Remote
    tip = behind(repo)
    assert answer(repo.ask()) == (0, "", "")
    assert answer(repo.ask(tip)) == (0, "", "")


def test_a_commit_that_is_not_the_tip_is_not_an_update(repo):
    # lobster-trace: TRLC_GUI_Process.Update_From_Remote
    older = repo.merge(repo.base)
    repo.ref(TRACKING, repo.merge(older))
    assert answer(repo.ask(older)) == (1, "", "")


@pytest.mark.parametrize("state", ["equal", "ahead", "diverged"])
def test_a_master_that_is_not_just_behind_has_nothing_to_update(repo, state):
    # lobster-trace: TRLC_GUI_Process.Update_From_Remote
    if state != "equal":
        repo.ref("refs/heads/master", repo.merge(repo.base))
    if state == "diverged":
        repo.ref(TRACKING, repo.commit("theirs", repo.base))
    assert answer(repo.ask()) == (1, "", "")


@pytest.mark.parametrize("upstream", [
    "none", "local-branch", "local-master", "other-remote-branch",
    "no-tracking-ref"])
def test_only_a_remotes_master_counts(repo, upstream):
    # lobster-trace: TRLC_GUI_Process.Update_From_Remote
    # Whatever the upstream is, it has advanced only by merges.
    tip = behind(repo)
    if upstream == "none":
        repo.git("config", "--unset", "branch.master.remote")
        repo.git("config", "--unset", "branch.master.merge")
    elif upstream == "local-branch":
        repo.ref("refs/heads/feature", tip)
        repo.git("config", "branch.master.remote", ".")
        repo.git("config", "branch.master.merge", "refs/heads/feature")
    elif upstream == "local-master":
        repo.git("config", "branch.master.remote", ".")
    elif upstream == "other-remote-branch":
        repo.ref("refs/remotes/origin/feature", tip)
        repo.git("config", "branch.master.merge", "refs/heads/feature")
    else:
        repo.git("update-ref", "-d", TRACKING)
    assert answer(repo.ask()) == (2, "", "")
    assert answer(repo.ask(tip)) == (2, "", "")


def test_a_direct_commit_is_refused_and_named(repo):
    # lobster-trace: TRLC_GUI_Process.Update_From_Remote
    direct = repo.commit("made on master", repo.merge(repo.base))
    tip = repo.merge(direct)
    repo.ref(TRACKING, tip)
    short = repo.git("rev-parse", "--short", direct)
    assert answer(repo.ask(tip)) == (3, f"{short} made on master\n", "")


def test_every_direct_commit_is_named(repo):
    # lobster-trace: TRLC_GUI_Process.Update_From_Remote
    first = repo.commit("first", repo.base)
    repo.ref(TRACKING, repo.commit("second", first))
    done = repo.ask()
    assert done.returncode == 3
    assert [line.split(" ", 1)[1] for line in done.stdout.splitlines()] == [
        "second", "first"]


def test_a_direct_commit_that_a_merge_brought_in_is_accepted(repo):
    # lobster-trace: TRLC_GUI_Process.Update_From_Remote
    # Another clone merged the remote's master through its gate and pushed.
    direct = repo.commit("made on master", repo.merge(repo.base))
    tip = repo.commit("Merge the remote's master", repo.base, direct)
    repo.ref(TRACKING, tip)
    assert answer(repo.ask(tip)) == (0, "", "")


def test_a_commit_that_does_not_exist_is_not_an_update(repo):
    # lobster-trace: TRLC_GUI_Process.Update_From_Remote
    behind(repo)
    assert answer(repo.ask("0" * 39 + "1")) == (2, "", "")


def test_a_tag_named_master_is_not_taken_for_the_branch(repo):
    # lobster-trace: TRLC_GUI_Process.Update_From_Remote
    tip = behind(repo)
    repo.ref("refs/tags/master", tip)
    assert repo.ask().returncode == 0


@pytest.mark.parametrize("command", ["merge-base", "rev-list", "log"])
def test_a_git_command_that_fails_never_allows_the_update(
        repo, tmp_path, command):
    # lobster-trace: TRLC_GUI_Process.Update_From_Remote
    # log only runs to name direct commits, so give it one.
    repo.ref(TRACKING, repo.commit("made on master", repo.base))
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    (stubs / "git").write_text(
        f'#!/bin/sh\n[ "$1" = {command} ] && exit 128\n'
        f'exec "{shutil.which("git")}" "$@"\n')
    (stubs / "git").chmod(0o755)
    done = repo.ask(env={"PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}"})
    assert answer(done) == (2, "", "")
