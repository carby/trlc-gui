"""Build the traceability report and check it (Requirements_Traceability).

    uv run --locked python scripts/traceability.py

Runs the LOBSTER tools on requirements/ and tests/, writes the report to
build/lobster/ (report.lobster, and report.html to read in a browser), then
exits 1 if any of these is true:

- a requirement has no test and no `verified_without_test` justification,
  and isn't pending;
- a requirement has both: with a justification, LOBSTER counts it as covered
  even after its last test is gone;
- a test traces to no requirement and has no `# lobster-exclude:` reason;
- a test traces to a requirement that doesn't exist.

A requirement is pending while its roadmap item is open: the item's prose
names it as "Implement and verify `TRLC_GUI.<Name>`", or
`TRLC_GUI_Process.<Name>` for a process requirement. Once the item closes,
the requirement needs its test. scripts/check runs this as one of its steps.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path("build/lobster")
PENDING = re.compile(r"Implement and verify `(TRLC_GUI(?:_Process)?\.\w+)`")
OK = ("OK", "JUSTIFIED")


def run(*command):
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        sys.stdout.write(result.stdout)
        sys.stderr.write(result.stderr)
        sys.exit(f"traceability: {command[0]} failed")


def build_report():
    (ROOT / OUT).mkdir(parents=True, exist_ok=True)
    run("lobster-trlc", "--config", "lobster/trlc.yaml",
        "--out", str(OUT / "requirements.lobster"))
    run("lobster-python", "--activity", "--out", str(OUT / "tests.lobster"),
        "tests")
    run("lobster-report", "--lobster-config", "lobster/report.yaml",
        "--out", str(OUT / "report.lobster"))
    run("lobster-html-report", str(OUT / "report.lobster"),
        "--out", str(OUT / "report.html"))
    return json.loads((ROOT / OUT / "report.lobster").read_text())


def pending_requirements():
    names = set()
    for item in sorted((ROOT / "roadmap/items").glob("*.md")):
        names.update(PENDING.findall(item.read_text()))
    return names


def where(item):
    location = item["location"]
    path = Path(location["file"])
    if path.is_absolute():
        path = path.relative_to(ROOT)
    return f"{path}:{location['line']}"


def main():
    report = build_report()
    levels = {level["name"]: level["items"] for level in report["levels"]}
    pending = pending_requirements()

    problems = []
    tested = justified = waiting = 0
    for item in levels["requirements"]:
        if item.get("just_down") and item.get("ref_down"):
            problems.append(f"{where(item)}: {item['name']} has both tests "
                            "and verified_without_test: remove the field")
        if item["tracing_status"] == "OK":
            tested += 1
        elif item["tracing_status"] == "JUSTIFIED":
            justified += 1
        elif item["name"] in pending:
            waiting += 1
        else:
            problems.append(f"{where(item)}: {item['name']} has no test and "
                            "no verified_without_test, and no open roadmap "
                            "item")

    for item in levels["tests"]:
        if item["tracing_status"] not in OK:
            for message in item["messages"]:
                problems.append(f"{where(item)}: {item['name']}: {message}")

    print(f"traceability: {tested} requirements tested, {justified} "
          f"verified without a test, {waiting} pending on the roadmap")
    print(f"traceability: report in {OUT / 'report.html'}")
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
