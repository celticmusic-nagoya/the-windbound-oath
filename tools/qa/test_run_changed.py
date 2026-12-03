import json
import os
from pathlib import Path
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


if __name__ == "__main__":
    unittest.main()
