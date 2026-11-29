"""W167: read-only VRoid 2.16.0 reopen of the private W166 crown work copy.

Restores exact pinned bytes from a private Git blob (no public bytes), hands the file to the
existing qualified read-only startup, then packages fresh screenshots as private evidence.
No save, no writer transfer, no adoption. Failure evidence is quarantined privately.
"""
import base64, hashlib, io, json, os, sys, zipfile
from pathlib import Path

import morwen_public_recovery as r
import morwen_public_recovery_successor as s

BLOB = 'cad965cc0b9f560082f4cf0a7b5754a65701e152'
NATIVE_SHA = 'ac2166d24dc775a6d74e9c427b844a341549a25805f2d89086042492605baea3'
NATIVE_BYTES = 6234165
PARENT_SHA = '769f616f6ce2c7c6b279f6645bd08ee3b986e20548971ad581e666bc930b4218'
NAMES = {'meta.json', 'v1model/meta.json', 'v1model/data.bin', 'thumbnails/thumbnail.jpg'}
VIEWS = ('W167-art-front', 'W167-art-oblique', 'W167-art-profile', 'W167-art-top')


def git_sha(raw):
    return hashlib.sha1(b'blob %d\x00' % len(raw) + raw).hexdigest()


def check_native(raw):
    r.require(len(raw) == NATIVE_BYTES and r.sha(raw) == NATIVE_SHA and git_sha(raw) == BLOB)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        r.require(set(z.namelist()) == NAMES and len(z.infolist()) == 4 and z.testzip() is None)
        meta = json.loads(z.read('meta.json'))
        r.require([meta[k] for k in ('vroidVersionMajor', 'vroidVersionMinor', 'vroidVersionPatch')] == [2, 16, 0])
    return raw


def prepare(api, env, root):
    r.stage('W167_GATE'); s.gate(api, env)
    r.stage('W167_BLOB')
    m = api(env['DEST_TOKEN'], 'GET', r.BASE + '/git/blobs/' + BLOB, limit=16 * 1024 * 1024)
    r.require(m.get('sha') == BLOB and m.get('encoding') == 'base64' and m.get('size') == NATIVE_BYTES)
    raw = check_native(base64.b64decode(''.join(m['content'].split()), validate=True))
    dest = Path(env['RUNNER_TEMP']) / 'Morwen-resume.vroid'
    r.require(not dest.exists() and not dest.is_symlink())
    with dest.open('xb') as f:
        f.write(raw)
    dest.chmod(0o400)
    r.stage('W167_BYTES_VERIFIED')


def package(root, env, ok):
    ev = root / 'evidence'
    out = {}
    for name in ('resumed-editor',) + VIEWS:
        p = ev / (name + '.png')
        if p.is_file() and not p.is_symlink():
            b = p.read_bytes()
            if b.startswith(b'\x89PNG\r\n\x1a\n') and len(b) < 8 * 1024 * 1024:
                out[name + '.png'] = b
        t = ev / (name + '.txt')
        if t.is_file() and not t.is_symlink() and t.stat().st_size < 65536:
            out[name + '.txt'] = t.read_bytes()
    for name in ('reopen-status.txt', 'recovery-result.txt', 'W167-crash-index.txt', 'W167-crash-report.txt', 'W167-player-log.txt'):
        p = ev / name
        if p.is_file() and not p.is_symlink() and p.stat().st_size <= 400000:
            out[name] = p.read_bytes()
    src = Path(env['RUNNER_TEMP']) / 'Morwen-resume.vroid'
    unchanged = src.is_file() and r.sha(src.read_bytes()) == NATIVE_SHA
    out['receipt.json'] = json.dumps(dict(
        status='W167_WORKCOPY_READONLY_REOPEN_REVIEW_REQUIRED_NOT_ADOPTED' if ok else 'W167_WORKCOPY_REOPEN_FAILED_QUARANTINED',
        native_sha256=NATIVE_SHA, parent_native_sha256=PARENT_SHA, private_blob=BLOB, source_unchanged=unchanged,
        public_run_id=env['GITHUB_RUN_ID'], views=[v for v in VIEWS if v + '.png' in out],
        limitations=['Read-only reopen; no save or writer transfer.',
                     'Screenshots need art review against W133b W128-art views; same shortcut sequence, not pixel-registered.',
                     'Edited fields are stored strand points only; VRoid may regenerate from guide/UV records.']),
        sort_keys=True).encode()
    out['SHA256SUMS.json'] = json.dumps({k: r.sha(v) for k, v in out.items()}, sort_keys=True).encode()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_STORED) as z:
        for name, val in out.items():
            info = zipfile.ZipInfo(name); info.external_attr = 0o100600 << 16; z.writestr(info, val)
    return buf.getvalue()


def selftest():
    raw = b'x'
    assert git_sha(raw) == hashlib.sha1(b'blob 1\x00x').hexdigest()
    try:
        check_native(raw)
    except ValueError:
        pass
    else:
        raise AssertionError('bad native accepted')
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        root = Path(d); (root / 'evidence').mkdir()
        (root / 'evidence' / 'W167-art-front.png').write_bytes(b'\x89PNG\r\n\x1a\nabc')
        (root / 'evidence' / 'reopen-status.txt').write_text('X')
        z = zipfile.ZipFile(io.BytesIO(package(root, {'RUNNER_TEMP': d, 'GITHUB_RUN_ID': '1'}, False)))
        names = set(z.namelist())
        assert {'W167-art-front.png', 'reopen-status.txt', 'receipt.json', 'SHA256SUMS.json'} <= names
        rec = json.loads(z.read('receipt.json'))
        assert rec['status'].endswith('QUARANTINED') and rec['views'] == ['W167-art-front'] and rec['source_unchanged'] is False
    print('W167_SELFTEST_PASS')


if __name__ == '__main__':
    try:
        if sys.argv[1:] == ['--selftest']:
            selftest(); raise SystemExit(0)
        r.require(sys.argv[1:] in (['prepare'], ['publish-ok'], ['publish-failed']))
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'private-preservation'))
        from release_transport import request
        env = os.environ.copy(); root = Path(env['RUNNER_TEMP']) / 'morwen-private-recovery'
        r.require(root.is_dir() and not root.is_symlink() and root.stat().st_mode & 0o077 == 0)
        if sys.argv[1] == 'prepare':
            prepare(request, env, root)
        else:
            ok = sys.argv[1] == 'publish-ok'
            r.stage('W167_PUBLISH')
            r.publish_private(request, env, package(root, env, ok), 'recovery' if ok else 'front_trial_quarantine')
            print('W167_PRIVATE_EVIDENCE_PUBLISHED_' + ('REVIEW_REQUIRED' if ok else 'QUARANTINED'), flush=True)
    except SystemExit:
        raise
    except Exception:
        print('W167_BLOCKED_AT_' + r.STAGE, flush=True)
        raise SystemExit(1) from None
