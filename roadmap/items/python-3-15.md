+++
id = "python-3-15"
title = "Implement and test Supports_Python_3_15"
bucket = "later"
rank = 2
filed = 2026-12-15
updated = 2026-12-28
gate = "a test tagged `# lobster-trace: TRLC_GUI.Supports_Python_3_15` passes in CI"
blocked_on = "trlc installing on CPython 3.15: trlc 4.0.1 declares requires-python <3.15 and pins PyVCG[api]==1.0.12, which pins cvc5==1.3.4, which has no cp315 wheels"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Supports_Python_3_15` (Must since 2026-12-28):

> The trlc-gui command shall install and run on CPython 3.15.

Why: distributions are moving to 3.15, and Fedora 45 has it, so there trlc-gui installs only on the Python uv provides (`Python_With_Tk`), not on the distribution's own. pip and uv may also choose 3.15 when no interpreter is named.

Blocked in trlc, checked on 2026-12-15 with CPython 3.15.0b1:
- trlc 4.0.0, the latest, declares `requires-python <3.15`.
- It pins `PyVCG[api]==1.0.12` (the latest PyVCG), which pins `cvc5==1.3.4`. cvc5 1.3.4 has wheels for CPython 3.9 to 3.14 only, and cvc5 is compiled, so there is no source build to fall back on. cvc5 1.5.0 does have `cp315` wheels; the exact pins keep it out.
- So `trlc>=4.0.0,<5`, which trlc-gui needs, can't be installed on 3.15. A bare `pip install trlc` there silently backtracks to trlc 1.1.7, which has neither bound.

**2026-12-28: only trlc's limits stand in the way.** trlc 4.0.1, the newest, has the same ones. With them overridden, and cvc5 1.5.0, trlc-gui passed all of `tests/model` and `tests/ui` but `test_responsiveness.py`, which wasn't run, on uv's CPython 3.15.3. A package can't lift them for its users, so the fix has to come from trlc and PyVCG (`ask-for-python-3-15`). The first release goes ahead for 3.11 to 3.14.

Unblocked when a trlc 4.x release installs on 3.15 (its own bound raised, and a cvc5 with 3.15 wheels allowed). This is one of the GUI's needs to collect for the upstream trlc proposal.

Not implemented yet. Not in the test plan until this item is unblocked: adding its row to section 5 (likely Test, at System level: the installability test and the test suite on CPython 3.15) is part of the work then.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Supports_Python_3_15` passes in CI.
