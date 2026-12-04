import unittest
import os
import subprocess
import tempfile
from pathlib import Path
from scripts.pr_diff_review import changed_files, summarize


class ReportTests(unittest.TestCase):
    def test_empty(self):
        self.assertIn("No changed files", summarize([]))

    def test_source_and_secret(self):
        report = summarize([("M", "js/game.js"), ("A", "config/.env")])
        self.assertIn("Review behavior and regressions", report)
        self.assertIn("Check for credentials", report)

    def test_escapes_markdown_and_limits(self):
        report = summarize([("A", "foo|bar.js"), ("A", "x.js")] * 60)
        self.assertIn("foo\\|bar.js", report)
        self.assertIn("truncated", report)


class ReviewRegression(unittest.TestCase):
    def test_diverged_main_and_rename(self):
        cwd = Path.cwd()
        with tempfile.TemporaryDirectory() as folder:
            os.chdir(folder)
            try:
                def git(*args):
                    return subprocess.check_output(['git', *args], text=True).strip()
                git('init', '-q', '-b', 'main')
                git('config', 'user.email', 'qa@example.invalid')
                git('config', 'user.name', 'Fixture')
                Path('base.js').write_text('base\n')
                Path('fixture-secret.env').write_text('synthetic placeholder only\n')
                git('add', '.')
                git('commit', '-qm', 'root')
                git('checkout', '-qb', 'candidate')
                Path('candidate.js').write_text('candidate\n')
                git('mv', 'fixture-secret.env', 'renamed.txt')
                git('add', '.')
                git('commit', '-qm', 'candidate')
                head = git('rev-parse', 'HEAD')
                git('checkout', '-q', 'main')
                Path('main-only.js').write_text('main-only\n')
                git('add', '.')
                git('commit', '-qm', 'main-only')
                rows = changed_files(git('rev-parse', 'HEAD'), head)
                self.assertEqual(rows, [('A', 'candidate.js'), ('R100', 'renamed.txt', 'fixture-secret.env')])
                report = summarize(rows)
                self.assertIn('fixture-secret.env → renamed.txt', report)
                self.assertIn('Check for credentials', report)
                self.assertNotIn('main-only.js', report)
            finally:
                os.chdir(cwd)

    def test_workflow_is_config(self):
        report = summarize([('M', '.github/workflows/ci.yml'), ('M', 'config.yaml')])
        self.assertIn('Source/config files: **2**', report)
        self.assertEqual(report.count('Review behavior and regressions'), 2)


if __name__ == "__main__":
    unittest.main()
