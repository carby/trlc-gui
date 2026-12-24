+++
id = "installable-with-default-python"
title = "Installable with uv's default Python"
bucket = "later"
rank = 3
filed = 2026-12-15
updated = 2026-12-22
gate = "a plain `uv tool install trlc-gui` works where uv's default Python is free-threaded, or the install docs name the --python workaround and the upstream issue"
blocked_on = "cvc5 wheels for free-threaded CPython: no cvc5 release has one, and trlc pins cvc5 1.3.4 through PyVCG"
+++

A plain `uv tool install trlc-gui` fails on a machine whose newest installed Python is a free-threaded build, such as this one: outside a project, uv picks the newest stable interpreter, here CPython 3.14t, and trlc's dependency chain can't install on it. trlc 4.0.0 pins `PyVCG[api]==1.0.12`, which pins `cvc5==1.3.4`, and no cvc5 release, not even 1.5.0, has a free-threaded wheel. Found while building command-line-launch; the installability test sidesteps it by installing with the interpreter running the tests.

Why it matters: the install error names cvc5 and free-threading ABI tags, so a user has no idea it's about which Python they have, and Command_Line_Launch promises a command without naming an interpreter. A `requires-python` bound can't help: it can't exclude free-threaded builds alone.

Until upstream changes, the workaround is to name a regular build: `uv tool install --managed-python --python 3.13 trlc-gui`, as `Python_With_Tk` requires. Not 3.14: uv answers that with a free-threaded build if it is the only 3.14 it has. Done when either a plain install works on uv's default Python where that is free-threaded (cvc5 publishes free-threaded wheels and trlc allows that cvc5), or, as the interim, the install instructions name the `--python` workaround and the upstream issue. This is one of the GUI's needs to collect for the upstream trlc proposal.
