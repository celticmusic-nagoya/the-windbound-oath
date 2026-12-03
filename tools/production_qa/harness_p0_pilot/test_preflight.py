import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).with_name('preflight.py').resolve()


class TestPreflight(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)

    def check(self, name, content, expected):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        result = subprocess.run([sys.executable, str(SCRIPT), '--root', str(self.root), name], capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stderr)
        self.assertEqual(path.read_text(), content)
        self.assertEqual(json.loads(result.stdout)['results'][0]['status'], 'PASS' if expected == 0 else 'FAIL')

    def test_js(self): self.check('ok.mjs', 'export const a = 1;', 0)
    def test_bad_js(self): self.check('bad.mjs', 'const = ;', 1)
    def test_python(self): self.check('ok.py', 'def f(): return 1\n', 0)
    def test_bad_python(self): self.check('bad.py', 'def f(:\n', 1)
    def test_shell(self): self.check('ok.sh', 'if true; then echo ok; fi\n', 0)
    def test_bad_shell(self): self.check('bad.sh', 'if true; then\n', 1)
    def test_json(self): self.check('ok.json', '{"x":1}', 0)
    def test_bad_json(self): self.check('bad.json', '{"x":}', 1)
    def test_duplicate_json(self): self.check('dup.json', '{"x":1,"x":2}', 1)
    def test_nonfinite_json(self): self.check('nan.json', '{"x":NaN}', 1)
    def test_overflow_json(self): self.check('overflow.json', '{"x":1e999}', 1)
    def test_vendor(self): self.check('vendor/x.js', 'const a=1;', 1)
    def test_unsupported(self): self.check('x.txt', 'hello', 1)
    def test_missing(self):
        result = subprocess.run([sys.executable, str(SCRIPT), '--root', str(self.root), 'missing.py'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
    def test_escape(self):
        result = subprocess.run([sys.executable, str(SCRIPT), '--root', str(self.root), '../outside.py'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
    def test_symlink_escape(self):
        (self.root / 'link.py').symlink_to(SCRIPT)
        result = subprocess.run([sys.executable, str(SCRIPT), '--root', str(self.root), 'link.py'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)

    def test_symlink_to_vendor(self):
        vendor = self.root / 'vendor'
        vendor.mkdir()
        (vendor / 'x.py').write_text('x = 1')
        (self.root / 'alias.py').symlink_to(vendor / 'x.py')
        result = subprocess.run([sys.executable, str(SCRIPT), '--root', str(self.root), 'alias.py'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)['results'][0]['detail'], 'excluded path')


if __name__ == '__main__':
    unittest.main()
