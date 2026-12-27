def test_must_fail():
    # lobster-exclude: shows that the merge gate refuses a failing test
    assert False, "this pull request must not be merged"
