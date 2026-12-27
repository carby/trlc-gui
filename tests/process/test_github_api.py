"""What scripts/github_api.py does that the tests of the scripts that use it
don't show: lists in pages, and a token of the caller's."""

import json
import os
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
