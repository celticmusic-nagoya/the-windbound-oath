import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import verify_dropbox_readback as v


def pins(data):
    return (len(data), hashlib.sha256(data).hexdigest(),
            hashlib.sha256(b''.join(hashlib.sha256(data[i:i+v.BLOCK]).digest()
                                    for i in range(0, len(data), v.BLOCK))).hexdigest())


class ReadbackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dest = Path(self.tmp.name) / 'output.bin'

    def test_boundaries(self):
        for n in (0, 1, v.BLOCK-1, v.BLOCK, v.BLOCK+1, 2*v.BLOCK+19):
            with self.subTest(size=n):
                data = b'x'*n
                result = v.verify(io.BytesIO(data), self.dest, *pins(data))
                self.assertEqual(result['sha256'], pins(data)[1])
                self.assertEqual(result['dropbox_content_hash'], pins(data)[2])
                self.assertEqual(self.dest.read_bytes(), data)
                self.dest.unlink()

    def test_reject_bad_content(self):
        for data in (b'ab', b'abcd', b'xbc'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                v.verify(io.BytesIO(data), self.dest, *pins(b'abc'))
            self.assertEqual(list(self.dest.parent.iterdir()), [])

    def test_no_overwrite(self):
        self.dest.write_bytes(b'keep')
        with self.assertRaisesRegex(ValueError, 'OUTPUT_EXISTS'):
            v.verify(io.BytesIO(b'abc'), self.dest, *pins(b'abc'))
        self.assertEqual(self.dest.read_bytes(), b'keep')

    def test_no_overwrite_race(self):
        def race(src, dest):
            Path(dest).write_bytes(b'keep')
            raise FileExistsError
        with patch.object(v.os, 'link', side_effect=race), self.assertRaises(FileExistsError):
            v.verify(io.BytesIO(b'abc'), self.dest, *pins(b'abc'))
        self.assertEqual(self.dest.read_bytes(), b'keep')
        self.assertEqual(list(self.dest.parent.iterdir()), [self.dest])

    def test_urls(self):
        self.assertTrue(v.allowed('https://dl.dropboxusercontent.com/test?token=demo'))
        for url in ('http://dl.dropboxusercontent.com/test', 'https://dropboxusercontent.com.evil.invalid/',
                    'https://u@dl.dropboxusercontent.com/', 'https://dl.dropboxusercontent.com:444/',
                    'https://dl.dropboxusercontent.com/#x', 'https://dl.dropboxusercontent.com/\nx',
                    ' https://dl.dropboxusercontent.com/', 'https://dl.dropboxusercontent.com/'+'x'*8192):
            with self.subTest(url=url[:80]):
                self.assertFalse(v.allowed(url))

    def test_redirect_denied(self):
        with self.assertRaisesRegex(ValueError, 'REDIRECT_NOT_ALLOWED'):
            v.Redirect().redirect_request(None, None, 302, '', {}, 'https://example.invalid')

    def run_cli(self, args, url='https://dl.dropboxusercontent.com/demo?token=secret'):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(v.sys, 'argv', ['tool']+args), patch.object(v.sys, 'stdin', io.StringIO(url+'\n')), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            rc = v.main()
        self.assertNotIn('token=secret', stdout.getvalue()+stderr.getvalue())
        return rc, stdout.getvalue(), stderr.getvalue()

    def args(self, data=b'abc'):
        n, h, d = pins(data)
        return ['--size', str(n), '--sha256', h, '--content-hash', d, '--output', str(self.dest)]

    def test_invalid_preflight_no_get(self):
        args = self.args()
        args[3] = 'bad'
        with patch.object(v.urllib.request, 'build_opener') as opener:
            self.assertEqual(self.run_cli(args)[0], 1)
            self.dest.write_bytes(b'keep')
            self.assertEqual(self.run_cli(self.args())[0], 1)
            self.dest.unlink()
            self.dest = self.dest.parent/'missing'/'file'
            self.assertEqual(self.run_cli(self.args())[0], 1)
            opener.assert_not_called()

    def test_mock_get_and_no_head(self):
        with patch.object(v.urllib.request, 'build_opener') as build:
            opener = build.return_value
            response = MagicMock()
            response.status = 200
            response.read = io.BytesIO(b'abc').read
            opener.open.return_value.__enter__.return_value = response
            rc, out, _ = self.run_cli(self.args())
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out)['source'], 'DROPBOX_GET')
            self.assertEqual(opener.open.call_count, 1)
            self.assertEqual(opener.open.call_args.args[0].get_method(), 'GET')
            self.assertEqual(self.dest.read_bytes(), b'abc')

    def test_mock_network_failure_sanitized(self):
        with patch.object(v.urllib.request, 'build_opener') as build:
            build.return_value.open.side_effect = OSError('https://dl.dropboxusercontent.com/demo?token=secret')
            rc, _, err = self.run_cli(self.args())
            self.assertEqual(rc, 1)
            self.assertEqual(json.loads(err)['reason'], 'OSError')
            self.assertFalse(self.dest.exists())


    def test_short_reads_and_multiple_blocks(self):
        class Short(io.BytesIO):
            def read(self, n=-1):
                return super().read(min(n, 997))
        data = bytes(range(256)) * (v.BLOCK // 256 + 1)
        self.assertEqual(v.verify(Short(data), self.dest, *pins(data))['size'], len(data))
        self.assertEqual(self.dest.read_bytes(), data)

    def test_stream_failure_cleanup(self):
        stream = MagicMock()
        stream.read.side_effect = [b'a', OSError('broken stream')]
        with self.assertRaises(OSError):
            v.verify(stream, self.dest, *pins(b'abc'))
        self.assertEqual(list(self.dest.parent.iterdir()), [])

    def test_symlink_output_refused(self):
        target = self.dest.parent / 'missing'
        self.dest.symlink_to(target)
        with self.assertRaisesRegex(ValueError, 'OUTPUT_EXISTS'):
            v.verify(io.BytesIO(b'abc'), self.dest, *pins(b'abc'))
        self.assertTrue(self.dest.is_symlink())
        self.assertFalse(target.exists())

    def test_local_mode_cannot_claim_remote(self):
        src = self.dest.parent / 'src'
        src.write_bytes(b'abc')
        with patch.object(v.urllib.request, 'build_opener') as opener:
            rc, out, _ = self.run_cli(self.args() + ['--local-test', str(src)])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out)['source'], 'LOCAL_TEST_ONLY')
            opener.assert_not_called()

    def test_mock_non_200(self):
        with patch.object(v.urllib.request, 'build_opener') as build:
            response = build.return_value.open.return_value.__enter__.return_value
            response.status = 206
            rc, _, err = self.run_cli(self.args())
            self.assertEqual(rc, 1)
            self.assertEqual(json.loads(err)['reason'], 'HTTP_STATUS')
            response.read.assert_not_called()
            self.assertFalse(self.dest.exists())


if __name__ == '__main__':
    unittest.main()
