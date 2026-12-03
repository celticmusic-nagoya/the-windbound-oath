#!/usr/bin/env python3
"""Run regressions for the committed merge-base diff through tests/run_all.sh."""
import argparse
from importlib.metadata import PackageNotFoundError, version
import json
import os
import re
from pathlib import Path
import signal
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
from run_regressions import classification
DEV_GUARD_TESTS = (
    "tests/moss/dev_menu_runtime_guard.test.js",
    "tests/moss/public_dev_environment.test.js",
    "tests/moss/public_dev_browser.py",
)
DEV_GUARD_INPUTS = frozenset(("js/runtime-environment.js", *DEV_GUARD_TESTS))


def read_changes(base, head):
    output = subprocess.check_output(
        ["git", "diff", "--name-status", "--find-renames", "-z", base, head, "--"]
    )
    fields = iter(output.rstrip(b"\0").split(b"\0")) if output else iter(())
    changes = []
    for field in fields:
        status = field.decode("ascii")
        paths = [os.fsdecode(next(fields))]
        if status.startswith(("R", "C")):
            paths.append(os.fsdecode(next(fields)))
        changes.append({"status": status, "paths": paths})
    return changes


def tool_versions():
    versions = {"python": sys.version.split()[0]}
    try:
        versions["playwright"] = version("playwright")
    except PackageNotFoundError:
        versions["playwright"] = None

    for name, executable in (
        ("node", "node"),
        ("bash", "bash"),
        ("system_chromium", os.environ.get("PW_CHROMIUM_EXECUTABLE")),
    ):
        try:
            versions[name] = subprocess.check_output(
                [executable, "--version"], text=True
            ).splitlines()[0] if executable else None
        except (OSError, subprocess.CalledProcessError):
            versions[name] = None
    return versions


def run_regressions(report, evidence_dir):
    # Use a fresh destination so a previous results.tsv cannot be read as evidence.
    evidence_dir.mkdir(parents=False, exist_ok=False)
    output = evidence_dir / "selection.json"
    temporary = output.with_suffix(".tmp")

    def save():
        temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        temporary.replace(output)

    tests = report["tests"]
    planned = tests
    if report["mode"] == "FULL":
        planned = subprocess.check_output(
            ["bash", "tests/run_all.sh", "--list"], text=True
        ).splitlines()
    report["planned_tests"] = planned
    report.update(state="NOT_RUN", tools=tool_versions(), exit_code=None, results=[])
    save()
    if report["mode"] == "NO_CHANGES":
        return 0

    env = dict(os.environ, TEST_RESULTS_DIR=str(evidence_dir))
    interrupted = None

    def mark_interrupted(signum, _frame):
        nonlocal interrupted
        interrupted = interrupted or signum

    handlers = {sig: signal.signal(sig, mark_interrupted) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        report["state"] = "RUNNING"
        save()
        try:
            with subprocess.Popen(["bash", "tests/run_all.sh", *tests], env=env, start_new_session=True) as runner:
                while runner.poll() is None and interrupted is None:
                    try:
                        runner.wait(timeout=0.25)
                    except subprocess.TimeoutExpired:
                        continue
                if interrupted is not None or runner.returncode < 0:
                    try:
                        os.killpg(runner.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                try:
                    code = runner.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(runner.pid, signal.SIGKILL)
                    code = runner.wait()
        except OSError as error:
            report["error"] = str(error)
            code = 125
    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)
    summary = evidence_dir / "results.tsv"
    results = {}
    if summary.is_file():
        with summary.open("rb") as stream:
            if stream.readline() != b"test\texit_code\n":
                stream.seek(0, os.SEEK_END)
            for row in stream:
                match = re.fullmatch(rb"([^\t\r\n]+)\t([0-9]{1,3})\n", row)
                if match is None:
                    continue
                test = os.fsdecode(match[1])
                if test not in planned or int(match[2]) > 255:
                    continue
                exit_code = int(match[2])
                log = evidence_dir / (test.replace("/", "_") + ".log")
                output_text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
                label, _, _ = classification(test, exit_code, output_text)
                if exit_code == 77:
                    state = "SKIP"
                elif label != "合格":
                    state = "FAIL"
                elif not log.is_file():
                    state = "NOT_RUN"
                elif re.search(r"^SKIP(?:PED)?(?:[: \t]|$)|^OK \(skipped=[1-9]\d*\)$", output_text, re.MULTILINE):
                    state = "SKIP"
                else:
                    state = "PASS"
                results[test] = {"test": test, "exit_code": exit_code, "state": state}

    for test in planned:
        if test not in results:
            results[test] = {"test": test, "exit_code": None, "state": "NOT_RUN"}
    states = {row["state"] for row in results.values()}
    state = "FAIL" if code or "FAIL" in states else (
        "INCOMPLETE" if not states or states - {"PASS"} else "PASS"
    )
    if interrupted is not None or code < 0:
        state = "INTERRUPTED"
        report["signal"] = interrupted or -code
    report.update(state=state, exit_code=code, results=list(results.values()))
    save()
    if state == "INTERRUPTED":
        return 128 + report["signal"]
    return code or {"PASS": 0, "FAIL": 1, "INCOMPLETE": 2}[state]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="Base commit or local ref, such as origin/main")
    parser.add_argument("--plan", action="store_true", help="Print selection without running tests")
    parser.add_argument("--evidence-dir", type=Path, help="New directory for execution evidence")
    args = parser.parse_args()
    if not args.plan and args.evidence_dir is None:
        parser.error("--evidence-dir is required for execution")
    evidence_dir = args.evidence_dir.resolve() if args.evidence_dir else None
    os.chdir(ROOT)
    if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=normal", "-z"]):
        parser.error("use a clean checkout so the committed diff matches the tested inputs")

    base = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", f"{args.base}^{{commit}}"],
        text=True,
    ).strip()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    merge_base = subprocess.check_output(["git", "merge-base", base, head], text=True).strip()
    changes = read_changes(merge_base, head)

    # Select a narrow suite only for modifications to known existing files.
    # Deletions, renames, new/unknown files and settings always use full regression.
    if not changes:
        mode, tests = "NO_CHANGES", ()
    elif all(change["status"] == "M" and change["paths"][0] in DEV_GUARD_INPUTS
             for change in changes) and all(Path(test).is_file() for test in DEV_GUARD_TESTS):
        mode, tests = "DEV_GUARD", DEV_GUARD_TESTS
    else:
        mode, tests = "FULL", ()

    report = {"base": base, "merge_base": merge_base, "head": head,
              "changes": changes, "mode": mode, "tests": tests}
    print(json.dumps({**report, "state": "PLANNED" if args.plan else "NOT_RUN"}), flush=True)
    if args.plan:
        return 0
    return run_regressions(report, evidence_dir)


if __name__ == "__main__":
    raise SystemExit(main())
