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

    def test_unambiguous_path_display(self):
        report = summarize([('R100', '日本語\\|new`\t.js', 'fixture-secret\n\r.env'),
                            ('A', 'left\u202eright\u2066\x1b.py')])
        self.assertIn(r'fixture-secret\x0a\x0d.env → 日本語\x5c\|new\x60\x09.js', report)
        self.assertIn(r'left\u202eright\u2066\x1b.py', report)
        self.assertIn('Check for credentials', report)
        self.assertNotIn('\u202e', report)
        self.assertNotIn('\x1b', report)
        self.assertNotIn('\r', report)
        self.assertNotIn('\t', report)

    def test_path_truncation_is_visible(self):
        report = summarize([('A', 'a' * 260 + '.js')])
        self.assertIn('a' * 240 + ' [truncated]', report)
        self.assertNotIn('a' * 241, report)
        self.assertIn('Source/config files: **1**', report)

    @unittest.skipUnless(os.name == 'posix', 'raw-byte Git path fixture requires POSIX')
    def test_real_git_raw_filename_report(self):
        script = Path(__file__).resolve().parents[1] / 'scripts/pr_diff_review.py'
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def git(*args):
                return subprocess.check_output(['git', '-C', folder, *args], text=True).strip()
            git('init', '-q', '-b', 'main')
            git('config', 'user.email', 'qa@example.invalid')
            git('config', 'user.name', 'Fixture')
            git('commit', '--allow-empty', '-qm', 'base')
            base = git('rev-parse', 'HEAD')
            raw = b'raw-\xff-\n-\t.js'
            with open(os.path.join(os.fsencode(folder), raw), 'wb') as output:
                output.write(b'fixture only\n')
            (root / '通常名.py').write_text('x=1\n', encoding='utf-8')
            git('add', '.')
            git('commit', '-qm', 'candidate')
            head = git('rev-parse', 'HEAD')
            output = root / 'report.md'
            result = subprocess.run(['python3', str(script), '--base', base, '--head', head,
                                     '--output', str(output)], cwd=root, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = output.read_text(encoding='utf-8')
            self.assertIn(r'raw-\xff-\x0a-\x09.js', report)
            self.assertIn('通常名.py', report)
            self.assertIn('Source/config files: **2**', report)
            self.assertEqual(len([line for line in report.splitlines() if line.startswith('| A |')]), 2)

    def test_workflow_is_config(self):
        report = summarize([('M', '.github/workflows/ci.yml'), ('M', 'config.yaml')])
        self.assertIn('Source/config files: **2**', report)
        self.assertEqual(report.count('Review behavior and regressions'), 2)


if __name__ == "__main__":
    unittest.main()
