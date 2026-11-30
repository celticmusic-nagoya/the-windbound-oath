"""W171: read-only VRoid 2.16.0 reopen of the private W171 new-custom hair work copy (all legacy hair groups replaced).

Restores exact pinned bytes from a private Git blob (no public bytes), hands the file to the
existing qualified read-only startup, then packages fresh screenshots as private evidence.
No save, no writer transfer, no adoption. Failure evidence is quarantined privately.
"""
import base64, hashlib, io, json, os, sys, zipfile
from pathlib import Path

import morwen_public_recovery as r
import morwen_public_recovery_successor as s

BLOB = 'bfb447ab94b48becd4de76eb184b6a70714d7d9e'
NATIVE_SHA = '9d81aea4cf2c085027e76fcf4d2f33fdc2a1c5a76acdd46fc5e497fad89d083a'
NATIVE_BYTES = 6214954
PARENT_SHA = '26f483c0cd7c73ce049e91687e75f20d0180de2778ee18eea9377af4b3a2a3a9'
NAMES = {'meta.json', 'v1model/meta.json', 'v1model/data.bin', 'thumbnails/thumbnail.jpg'}
VIEWS = ('W171-art-front', 'W171-art-oblique', 'W171-art-profile', 'W171-art-top', 'W171-head-front', 'W171-head-oblique', 'W171-head-profile', 'W171-head-back')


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
    r.stage('W171_GATE'); s.gate(api, env)
    r.stage('W171_BLOB')
    m = api(env['DEST_TOKEN'], 'GET', r.BASE + '/git/blobs/' + BLOB, limit=16 * 1024 * 1024)
    r.require(m.get('sha') == BLOB and m.get('encoding') == 'base64' and m.get('size') == NATIVE_BYTES)
    raw = check_native(base64.b64decode(''.join(m['content'].split()), validate=True))
    dest = Path(env['RUNNER_TEMP']) / 'Morwen-resume.vroid'
    r.require(not dest.exists() and not dest.is_symlink())
    with dest.open('xb') as f:
        f.write(raw)
    dest.chmod(0o400)
    r.stage('W171_BYTES_VERIFIED')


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
    for name in ('reopen-status.txt', 'recovery-result.txt', 'W171-crash-index.txt', 'W171-crash-report.txt', 'W171-player-log.txt'):
        p = ev / name
        if p.is_file() and not p.is_symlink() and p.stat().st_size <= 400000:
            out[name] = p.read_bytes()
    src = Path(env['RUNNER_TEMP']) / 'Morwen-resume.vroid'
    unchanged = src.is_file() and r.sha(src.read_bytes()) == NATIVE_SHA
    out['receipt.json'] = json.dumps(dict(
        status='W171_WORKCOPY_READONLY_REOPEN_REVIEW_REQUIRED_NOT_ADOPTED' if ok else 'W171_WORKCOPY_REOPEN_FAILED_QUARANTINED',
        native_sha256=NATIVE_SHA, parent_native_sha256=PARENT_SHA, private_blob=BLOB, source_unchanged=unchanged,
        public_run_id=env['GITHUB_RUN_ID'], views=[v for v in VIEWS if v + '.png' in out],
        limitations=['Read-only reopen; no save or writer transfer.',
                     'Screenshots need art review against W170 views; same shortcut sequence plus head close-ups, not pixel-registered.',
                     'New strands are authored records (points, guide-surface uv, normals, width); hair bone groups dropped; front material still shared.']),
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
        (root / 'evidence' / 'W171-art-front.png').write_bytes(b'\x89PNG\r\n\x1a\nabc')
        (root / 'evidence' / 'reopen-status.txt').write_text('X')
        z = zipfile.ZipFile(io.BytesIO(package(root, {'RUNNER_TEMP': d, 'GITHUB_RUN_ID': '1'}, False)))
        names = set(z.namelist())
        assert {'W171-art-front.png', 'reopen-status.txt', 'receipt.json', 'SHA256SUMS.json'} <= names
        rec = json.loads(z.read('receipt.json'))
        assert rec['status'].endswith('QUARANTINED') and rec['views'] == ['W171-art-front'] and rec['source_unchanged'] is False
    print('W171_SELFTEST_PASS')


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
            r.stage('W171_PUBLISH')
            r.publish_private(request, env, package(root, env, ok), 'recovery' if ok else 'front_trial_quarantine')
            print('W171_PRIVATE_EVIDENCE_PUBLISHED_' + ('REVIEW_REQUIRED' if ok else 'QUARANTINED'), flush=True)
    except SystemExit:
        raise
    except Exception:
        print('W171_BLOCKED_AT_' + r.STAGE, flush=True)
        raise SystemExit(1) from None
