import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest
from changed_preflight import run


class RealGitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.email', 'qa@example.invalid')
        self.git('config', 'user.name', 'Fixture')
        self.write('old.py', 'x=1\n')
        self.write('deleted.py', 'x=2\n')
        self.commit()
        self.git('checkout', '-qb', 'candidate')

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.root), *args], stderr=subprocess.PIPE).decode().strip()

    def write(self, name, content):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)

    def commit(self):
        self.git('add', '.')
        self.git('commit', '-qm', 'fixture')
        return self.git('rev-parse', 'HEAD')

    def compare(self):
        return run(self.root, self.git('rev-parse', 'main'), self.git('rev-parse', 'HEAD'))

    def test_diverged_base(self):
        self.write('candidate.py', 'x=3\n')
        self.commit()
        self.git('checkout', '-q', 'main')
        self.write('unrelated.js', 'invalid !!')
        self.commit()
        self.git('checkout', '-q', 'candidate')
        r = self.compare()
        self.assertEqual([x['path'] for x in r['results']], ['candidate.py'])
        self.assertEqual(r['status'], 'PASS')
        self.assertEqual(r['results'][0]['sha256'], hashlib.sha256(b'x=3\n').hexdigest())

    def test_rename_and_delete(self):
        self.git('mv', 'old.py', 'new.py')
        self.git('rm', 'deleted.py')
        self.commit()
        self.assertEqual([x['path'] for x in self.compare()['results']], ['new.py'])

    def test_invalid_python(self):
        self.write('bad.py', 'def f(:\n')
        self.commit()
        self.assertEqual(self.compare()['status'], 'FAIL')

    def test_invalid_js(self):
        self.write('bad.mjs', 'const = ;\n')
        self.commit()
        self.assertEqual(self.compare()['status'], 'FAIL')

    def test_valid_js(self):
        self.write('ok.cjs', 'module.exports = 1;\n')
        self.commit()
        self.assertEqual(self.compare()['status'], 'PASS')

    def test_no_applicable(self):
        self.write('notes.md', 'ok')
        self.commit()
        self.assertEqual(self.compare()['status'], 'NO_APPLICABLE_FILES')

    def test_exclusion(self):
        self.write('vendor/bad.js', 'const = ;\n')
        self.commit()
        r = self.compare()
        self.assertEqual(r['status'], 'NO_APPLICABLE_FILES')
        self.assertEqual(r['excluded_paths'], ['vendor/bad.js'])

    def test_spaces_newlines_dash(self):
        self.write('-line break\nname.py', 'x=2\n')
        self.commit()
        self.assertEqual(self.compare()['results'][0]['path'], '-line break\nname.py')

    def test_symlink(self):
        (self.root / 'link.py').symlink_to('old.py')
        self.commit()
        self.assertEqual(self.compare()['status'], 'FAIL')

    def test_dirty(self):
        self.write('old.py', 'x=9\n')
        with self.assertRaisesRegex(ValueError, 'clean'):
            self.compare()

    def test_invalid_ref(self):
        with self.assertRaisesRegex(ValueError, 'immutable'):
            run(self.root, 'main', self.git('rev-parse', 'HEAD'))

    def test_shallow_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            clone = Path(folder) / "shallow"
            subprocess.run(["git", "clone", "-q", "--depth=1", self.root.as_uri(), str(clone)], check=True)
            head = subprocess.check_output(["git", "-C", str(clone), "rev-parse", "HEAD"], text=True).strip()
            with self.assertRaisesRegex(ValueError, "complete ancestry"):
                run(clone, head, head)

    def test_wrong_checkout(self):
        self.write('new.py', 'x=3\n')
        candidate = self.commit()
        self.git('checkout', '-q', 'main')
        with self.assertRaisesRegex(ValueError, 'exact clean'):
            run(self.root, self.git('rev-parse', 'main'), candidate)


if __name__ == '__main__':
    unittest.main()
