"""Synthetic-only regression of the actual protected worker; no network or native data."""
import ast
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import transfer_private_release as sender
import receive_morwen_transfer as receiver

VIEWS = ('front', 'left4', 'left8', 'right4')
VRM = b'fixture-only' * 8192


def archive(fault=None):
    files = {'Morwen-transfer.vrm': VRM, **{'views/' + v + '.png': v.encode() for v in VIEWS}}
    receipt = dict(scope='PRIVATE_TRANSFER_CANDIDATE_REVIEW_REQUIRED', native_sha256=sender.SOURCE,
                   vrm_structure={'version': '1.0'}, vrm_sha256=sender.sha(VRM),
                   capture_sha256={v: sender.sha(files['views/' + v + '.png']) for v in VIEWS})
    if fault == 'source':
        receipt['native_sha256'] = '0' * 64
    files['transfer-receipt.json'] = json.dumps(receipt).encode()
    manifest = {n: sender.sha(v) for n, v in files.items()}
    if fault == 'sha':
        manifest['Morwen-transfer.vrm'] = '0' * 64
    files['SHA256SUMS.json'] = json.dumps(manifest).encode()
    if fault == 'extra':
        files['unexpected'] = b'x'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for n, v in files.items():
            info = zipfile.ZipInfo(n)
            info.external_attr = (0o120777 if fault == 'mode' and n == 'views/front.png' else 0o100600) << 16
            z.writestr(info, v)
    raw = buf.getvalue()
    if fault and fault.startswith('crc:'):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            i = z.getinfo(fault[4:])
        pos = i.header_offset + 30 + len(i.filename.encode()) + len(i.extra)
        changed = bytearray(raw)
        changed[pos] ^= 1
        raw = bytes(changed)
    return raw


class Regression(unittest.TestCase):
    def test_package_and_receive(self):
        raw = archive()
        receipt, vrm = sender.package(raw, return_vrm=True)
        self.assertEqual(vrm, VRM)
        self.assertEqual(sender.package(raw), receipt)
        digest = sender.sha(raw)
        rel = dict(id=1, tag_name='morwen-transfer-run-42', draft=False, prerelease=True,
                   body=f'Private candidate, NOT_ADOPTED. Run 42; request 99; source revision {"a"*40}; ZIP SHA256 {digest}.',
                   assets=[dict(id=2, name='Morwen-transfer.zip', state='uploaded', size=len(raw), digest='sha256:'+digest)])
        replies = [dict(full_name=sender.DEST, private=True), rel, raw]
        with patch.object(receiver, 'package', wraps=sender.package) as verify:
            def api(token, method, url, **kwargs):
                self.assertEqual(method, 'GET')
                return replies.pop(0)
            output, received = receiver.receive(api, 'fixture-only', '42', '99', 'a'*40, digest)
            self.assertEqual(output, VRM)
            self.assertEqual(received['vrm_sha256'], sender.sha(VRM))
            verify.assert_called_once_with(raw, sender.SOURCE, return_vrm=True)
            self.assertFalse(replies)

    def test_bad_members_rejected_before_transport(self):
        for fault in ['source', 'sha', 'extra', 'mode'] + ['crc:'+n for n in sorted(sender.NAMES)]:
            with self.subTest(fault=fault):
                raw = archive(fault)
                with self.assertRaises((ValueError, zipfile.BadZipFile)):
                    sender.transfer(raw, 'fixture-only', '42', 'a'*40, '99', lambda *a, **k: self.fail('unexpected API'))
                with self.assertRaises((ValueError, zipfile.BadZipFile)):
                    sender.package(raw, return_vrm=True)

    def test_worker_helpers_and_fail_closed(self):
        path = Path(__file__).with_name('vrm_export_session.sh')
        subprocess.run(['bash', '-n', str(path)], check=True)
        body = path.read_text().split("<<'PY'\n", 1)[1].rsplit('\nPY\n', 1)[0]
        compile(body, str(path), 'exec')
        tree = ast.parse(body)
        helpers = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'export_ready']
        names = {'TITLE', 'MENU', 'OPTIONS'}
        helpers = [n for n in tree.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets)] + helpers
        ns = {}
        exec(compile(ast.Module(body=helpers, type_ignores=[]), '<helpers>', 'exec'), ns)
        ready = ns['export_ready']
        text = ns['TITLE']+'|Export as VRM|Upload to VRoid Hub'
        self.assertTrue(ready(text, (1024, 768), 'menu'))
        for bad in ['|Replace', '|Export as VRM', '|VRM Settings']:
            self.assertFalse(ready(text+bad, (1024, 768), 'menu'))
        self.assertFalse(ready(text, (800, 600), 'menu'))


    def test_slow_observations_and_deadline(self):
        import time
        import types
        body = Path(__file__).with_name('vrm_export_session.sh').read_text().split("<<'PY'\n", 1)[1].rsplit('\nPY\n', 1)[0]
        tree = ast.parse(body)
        names = {'TITLE', 'MENU', 'OPTIONS'}
        selected = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in {'export_ready', 'wait_export'}) or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets))]
        ns = {'time': time}
        exec(compile(ast.Module(body=selected, type_ignores=[]), '<wait>', 'exec'), ns)
        good = ns['TITLE'] + '|Export as VRM|Upload to VRoid Hub'
        for texts, latency, budget, expected, count in [
            ([good, good], 3.2, 20, True, 2),
            ([good, 'unknown', good, good], 3.2, 20, True, 4),
            ([good, good], 3.2, 5, False, 2),
            (['unknown'] * 8, 3.2, 20, False, 6),
        ]:
            with self.subTest(budget=budget, expected=expected, count=count):
                now = [0.0]
                calls = []
                def sleep(seconds): now[0] += seconds
                def observe(label):
                    text = texts[len(calls)]
                    calls.append(label)
                    now[0] += latency
                    return label, text, types.SimpleNamespace(size=(1024, 768))
                if expected:
                    ns['wait_export'](observe, 'menu', timeout=budget, clock=lambda: now[0], sleep=sleep)
                else:
                    with self.assertRaises(TimeoutError):
                        ns['wait_export'](observe, 'menu', timeout=budget, clock=lambda: now[0], sleep=sleep)
                self.assertEqual(len(calls), count)


if __name__ == '__main__':
    unittest.main()
