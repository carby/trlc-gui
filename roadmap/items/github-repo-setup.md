+++
id = "github-repo-setup"
title = "Set up and protect the GitHub repository"
bucket = "now"
rank = 1
filed = 2026-12-26
gate = "tests tagged `# lobster-trace: TRLC_GUI_Process.Repository_Settings` pass in CI, scripts/setup-github has been applied to carby/trlc-gui, and scripts/setup-github --check then finds no difference"

[refs]
files = ["requirements/process.trlc", "docs/process/activity-diagrams.md", "docs/process/use-cases.md", "docs/test-plan.md", "README.md"]
+++

Implement and verify `TRLC_GUI_Process.Repository_Settings` (Should), and carry out the verification of `TRLC_GUI_Process.Protected_Remote_Master` (Must).

What is wrong: the repository is on GitHub, public, since 2026-12-26, with GitHub's default settings. Nothing protects its master, and squashed and rebased merges, which `Update_From_Remote` refuses, are allowed.

Why it matters: the merge gate is in each clone, so it can't stop a push from a clone without it.

The design is in `docs/process/activity-diagrams.md`, diagram 6: a script, `scripts/setup-github`, that holds the settings, applies them and checks them. The owner is excepted from the protection for now, force pushes included; that was decided on 2026-12-26. Running the merge gate on GitHub is not part of this item.

Done when the script has been applied, `README.md` tells how to use it, and the gate is met.
