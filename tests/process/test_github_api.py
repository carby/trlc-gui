"""What scripts/github_api.py does that the tests of the scripts that use it
don't show: lists in pages, and a token of the caller's."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import github_api  # noqa: E402

# Three pages behind a cursor. Like GitHub's list of activities, it ignores
# a page number. Each request is logged with the token it came with.
GH = r'''
import json, os, sys
path = sys.argv[-1]
with open(os.environ["LOG"], "a") as log:
    print(json.dumps([path, os.environ.get("GH_TOKEN")]), file=log)
name, _, query = path.partition("?")
cursor = query.removeprefix("after=") if "after=" in query else "0"
head = "HTTP/2.0 200 OK\nContent-Type: application/json\r\n"
if int(cursor) < 2:
    url = f"https://api.github.com/{name}?after={int(cursor) + 1}"
    head += f'Link: <{url}>; rel="next", <https://api.github.com/list?before=x>; rel="prev"\r\n'
items = [int(cursor) * 2, int(cursor) * 2 + 1]
body = {"items": items} if name == "keyed" else items
sys.stdout.write(head + "\r\n" + json.dumps(body))
'''


@pytest.fixture
def requests(tmp_path, monkeypatch):
    gh = tmp_path / "gh"
    gh.write_text(f"#!{sys.executable} -SI\n{GH}")
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setenv("LOG", str(tmp_path / "log"))
    monkeypatch.setenv("GH_TOKEN", "own")
    return lambda: [json.loads(line) for line in
                    (tmp_path / "log").read_text().splitlines()]


def test_a_list_is_read_to_its_last_page(requests):
    # lobster-exclude: a helper of the scripts, which have the requirements
    assert github_api.pages("list?ref=x") == [0, 1, 2, 3, 4, 5]
    assert [path for path, _ in requests()] == [
        "list?ref=x&per_page=100", "list?after=1", "list?after=2"]


def test_a_list_inside_an_object_is_found_by_its_key(requests):
    # lobster-exclude: a helper of the scripts, which have the requirements
    assert github_api.pages("keyed", "items") == [0, 1, 2, 3, 4, 5]


def test_a_token_is_used_for_its_own_request_only(requests):
    # lobster-exclude: a helper of the scripts, which have the requirements
    github_api.api("GET", "list", token="another")
    github_api.api("GET", "list")
    assert [token for _, token in requests()] == ["another", "own"]
    assert os.environ["GH_TOKEN"] == "own"


@pytest.mark.parametrize("description, message", [
    ("Because.", "Because.\n\nPull-request: #5"),
    ("Because.\r\n\r\n- one\r\n\r\n",
     "Because.\n\n- one\n\nPull-request: #5"),
    # Beside other trailers, or GitHub would no longer see those.
    ("Because.\n\nCo-Authored-By: A <a@b>\nFixes: #1\n",
     "Because.\n\nCo-Authored-By: A <a@b>\nFixes: #1\nPull-request: #5"),
    # Not a paragraph of trailers.
    ("Because.\n\nFixes: #1\nand more",
     "Because.\n\nFixes: #1\nand more\n\nPull-request: #5"),
    ("See\n\nhttps://example.com/x",
     "See\n\nhttps://example.com/x\n\nPull-request: #5"),
    # Nothing but trailers, and a blank line that isn't empty.
    ("Co-Authored-By: A <a@b>", "Co-Authored-By: A <a@b>\nPull-request: #5"),
    ("Because.\r\n \r\nFixes:#1", "Because.\n \nFixes:#1\nPull-request: #5"),
])
def test_the_number_is_the_last_line_of_the_message(description, message):
    # lobster-trace: TRLC_GUI_Process.Linear_Master
    assert github_api.commit_message(description, 5) == message


@pytest.mark.parametrize("description, message", [
    ("Because.", "Because.\n\nRelease: minor\nPull-request: #5"),
    ("Because.\n\nFixes: #1\n",
     "Because.\n\nFixes: #1\nRelease: minor\nPull-request: #5"),
])
def test_the_part_of_the_version_comes_before_the_number(description, message):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    assert github_api.commit_message(description, 5, "minor") == message


def test_git_sees_the_number_and_the_trailers_beside_it():
    # lobster-trace: TRLC_GUI_Process.Linear_Master
    for above in "", "Because.\n\n":
        message = github_api.commit_message(
            f"{above}Co-Authored-By: A <a@b>", 5)
        seen = subprocess.run(
            ["git", "interpret-trailers", "--parse"], text=True, check=True,
            input=f"Title\n\n{message}\n", capture_output=True).stdout
        assert seen == "Co-Authored-By: A <a@b>\nPull-request: #5\n"
