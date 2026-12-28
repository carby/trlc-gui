+++
id = "ask-for-python-3-15"
title = "Ask trlc and PyVCG to support Python 3.15"
bucket = "later"
rank = 9
filed = 2026-12-28
gate = "the request is posted to trlc and to PyVCG, with the user's OK on its text, and linked here"
blocked_on = "when to ask, and whether as an issue or a pull request: the user put it in Later on 2026-12-28"

[refs]
files = ["docs/trlc-upstream-wishlist.md"]
+++

Ask the two projects to lift the limits that keep trlc-gui, and trlc itself, from installing on CPython 3.15: `Supports_Python_3_15` is a Must, and trlc-gui can't meet it alone.

What to ask for:
- **PyVCG** 1.0.12 pins `cvc5==1.3.4`, which has no build for 3.15. cvc5 has had one since 1.4.0. Allow a newer cvc5.
- **trlc** 4.0.1 declares `requires-python <3.15` and pins `PyVCG[api]==1.0.12`. Allow 3.15 and the newer PyVCG.

What to tell them, from 2026-12-28: with both limits overridden, trlc 4.0.1 and cvc5 1.5.0 on uv's CPython 3.15.3, trlc-gui's model tests (237) and UI tests (332, without the timing test) pass. That uses trlc's parser and checks, not its `--verify`, which is what uses cvc5, so trlc's own tests have to show that.

Posting is public, so the user approves the text first. `python-3-15` is the work in trlc-gui once they have released it.
