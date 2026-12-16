import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest


MODULE_DIR = Path(__file__).resolve().parent


class RunChangedTest(unittest.TestCase):
    def test_sigterm_recovers_complete_rows_and_ignores_torn_row(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            (root / "tests/run_all.sh").write_text(
                'printf "test\\texit_code\\nfirst.test.js\\t0\\nsecond.test.js\\t1" > "$TEST_RESULTS_DIR/results.tsv"\n'
                'printf "PASS\\n" > "$TEST_RESULTS_DIR/first.test.js.log"\n'
                'touch "$TEST_RESULTS_DIR/ready"\n'
                'sleep 30\n'
            )
            destination = root / "evidence"
            code = (
                "from pathlib import Path; import sys; from run_changed import run_regressions; "
                "raise SystemExit(run_regressions({'mode':'DEV_GUARD',"
                "'tests':['first.test.js','second.test.js']}, Path(sys.argv[1])))"
            )
            with subprocess.Popen(
                [sys.executable, "-B", "-c", code, str(destination)],
                cwd=root,
                env=dict(os.environ, PYTHONPATH=str(MODULE_DIR)),
            ) as process:
                try:
                    deadline = time.monotonic() + 10
                    while not (destination / "ready").exists() and time.monotonic() < deadline:
                        time.sleep(0.05)
                    self.assertTrue((destination / "ready").exists())
                    process.send_signal(signal.SIGTERM)
                    self.assertEqual(process.wait(timeout=10), 143)
                finally:
                    if process.poll() is None:
                        process.kill()

            report = json.loads((destination / "selection.json").read_text())
            self.assertEqual(report["state"], "INTERRUPTED")
            self.assertEqual(report["signal"], signal.SIGTERM)
            self.assertEqual([row["state"] for row in report["results"]], ["PASS", "NOT_RUN"])


    def test_mixed_format_dispatch_and_failure(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            tests = root / "tests"
            tests.mkdir()
            project_tests = MODULE_DIR.parents[1] / "tests"
            for name in ("run_all.sh", "run_python.py"):
                shutil.copyfile(project_tests / name, tests / name)
            (root / "index.html").write_text("fixture")
            (root / "tools").mkdir()
            (root / "tools/qa_fixture.py").write_text("VALUE = 42\n")
            (tests / "helpers").mkdir()
            (tests / "helpers/fault.py").write_text("raise RuntimeError('requires an explicit fault argument')")
            (tests / "helpers/oracle.py").write_text("VALUE = 42\n")
            files = {
                "basic.test.js": "console.log('PASS js')",
                "common.test.cjs": "require('node:assert').ok(true); process.exit(7)",
                "module.test.mjs": "import assert from 'node:assert'; await Promise.resolve(); assert.ok(true)",
                "python.py": "from tools.qa_fixture import VALUE; assert VALUE == 42; print('PASS python root import')",
            }
            for name, source in files.items():
                (tests / name).write_text(source)
            (tests / "ignored.mjs").write_text("throw new Error('not a test file')")
            (tests / "bad.test.ts").write_text("throw new Error('unsupported')")

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

            git("init", "-q")
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "-c", "core.hooksPath=/dev/null", "commit", "-qm", "fixture")
            git("update-ref", "refs/remotes/origin/main", git("rev-parse", "HEAD"))
            expected_paths = sorted(f"tests/{name}" for name in files)
            shell_list = subprocess.check_output(["bash", "tests/run_all.sh", "--list"], cwd=root, text=True)
            self.assertEqual(shell_list.splitlines(), expected_paths)

            shell_out = root.parent / (root.name + "-shell")
            try:
                shell = subprocess.run(["bash", "tests/run_all.sh"], cwd=root,
                                       env={**{k: v for k, v in os.environ.items() if k != 'PYTHONPATH'},
                                            'TEST_RESULTS_DIR': str(shell_out)}, timeout=20)
                self.assertEqual(shell.returncode, 1)
                lines = (shell_out / "results.tsv").read_text().splitlines()[1:]
                self.assertEqual(dict(line.split("\t") for line in lines),
                                 {path: "7" if path.endswith(".cjs") else "0" for path in expected_paths})
            finally:
                shutil.rmtree(shell_out, ignore_errors=True)

            code = ("import pathlib,sys,run_regressions as qa; "
                    "qa.ROOT=pathlib.Path.cwd(); qa.main()")
            with TemporaryDirectory() as evidence:
                qa = subprocess.run([sys.executable, "-B", "-c", code, "--out", evidence,
                                     "--timeout", "10", "--port", "8787"],
                                    cwd=root, env=dict(os.environ, PYTHONPATH=str(MODULE_DIR)), timeout=25)
                self.assertEqual(qa.returncode, 1)
                rows = json.loads((Path(evidence) / "results.json").read_text())["results"]
                self.assertEqual([row["test"] for row in rows], expected_paths)
                self.assertEqual([row["exit_code"] for row in rows], [0, 7, 0, 0],
                                 (Path(evidence) / "tests_python.py.log").read_text())


if __name__ == "__main__":
    unittest.main()
