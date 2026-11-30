"""W168: read-only VRoid 2.16.0 reopen of the private W168 new-custom hair work copy (all legacy hair groups replaced).

Restores exact pinned bytes from a private Git blob (no public bytes), hands the file to the
existing qualified read-only startup, then packages fresh screenshots as private evidence.
No save, no writer transfer, no adoption. Failure evidence is quarantined privately.
"""
import base64, hashlib, io, json, os, sys, zipfile
from pathlib import Path

import morwen_public_recovery as r
import morwen_public_recovery_successor as s

BLOB = 'ae05ea43936332d03cebeb0b01cfa4b356f367d5'
NATIVE_SHA = '505b8f2e08e70396dc61cdfd77bef8469ff1e02176bed747a072422cfbb4d741'
NATIVE_BYTES = 6216549
PARENT_SHA = '769f616f6ce2c7c6b279f6645bd08ee3b986e20548971ad581e666bc930b4218'
NAMES = {'meta.json', 'v1model/meta.json', 'v1model/data.bin', 'thumbnails/thumbnail.jpg'}
VIEWS = ('W168-art-front', 'W168-art-oblique', 'W168-art-profile', 'W168-art-top', 'W168-head-front', 'W168-head-oblique', 'W168-head-profile', 'W168-head-back')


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
    r.stage('W168_GATE'); s.gate(api, env)
    r.stage('W168_BLOB')
    m = api(env['DEST_TOKEN'], 'GET', r.BASE + '/git/blobs/' + BLOB, limit=16 * 1024 * 1024)
    r.require(m.get('sha') == BLOB and m.get('encoding') == 'base64' and m.get('size') == NATIVE_BYTES)
    raw = check_native(base64.b64decode(''.join(m['content'].split()), validate=True))
    dest = Path(env['RUNNER_TEMP']) / 'Morwen-resume.vroid'
    r.require(not dest.exists() and not dest.is_symlink())
    with dest.open('xb') as f:
        f.write(raw)
    dest.chmod(0o400)
    r.stage('W168_BYTES_VERIFIED')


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
    for name in ('reopen-status.txt', 'recovery-result.txt', 'W168-crash-index.txt', 'W168-crash-report.txt', 'W168-player-log.txt'):
        p = ev / name
        if p.is_file() and not p.is_symlink() and p.stat().st_size <= 400000:
            out[name] = p.read_bytes()
    src = Path(env['RUNNER_TEMP']) / 'Morwen-resume.vroid'
    unchanged = src.is_file() and r.sha(src.read_bytes()) == NATIVE_SHA
    out['receipt.json'] = json.dumps(dict(
        status='W168_WORKCOPY_READONLY_REOPEN_REVIEW_REQUIRED_NOT_ADOPTED' if ok else 'W168_WORKCOPY_REOPEN_FAILED_QUARANTINED',
        native_sha256=NATIVE_SHA, parent_native_sha256=PARENT_SHA, private_blob=BLOB, source_unchanged=unchanged,
        public_run_id=env['GITHUB_RUN_ID'], views=[v for v in VIEWS if v + '.png' in out],
        limitations=['Read-only reopen; no save or writer transfer.',
                     'Screenshots need art review against W167 (W166) views; same shortcut sequence plus head close-ups, not pixel-registered.',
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
        (root / 'evidence' / 'W168-art-front.png').write_bytes(b'\x89PNG\r\n\x1a\nabc')
        (root / 'evidence' / 'reopen-status.txt').write_text('X')
        z = zipfile.ZipFile(io.BytesIO(package(root, {'RUNNER_TEMP': d, 'GITHUB_RUN_ID': '1'}, False)))
        names = set(z.namelist())
        assert {'W168-art-front.png', 'reopen-status.txt', 'receipt.json', 'SHA256SUMS.json'} <= names
        rec = json.loads(z.read('receipt.json'))
        assert rec['status'].endswith('QUARANTINED') and rec['views'] == ['W168-art-front'] and rec['source_unchanged'] is False
    print('W168_SELFTEST_PASS')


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
            r.stage('W168_PUBLISH')
            r.publish_private(request, env, package(root, env, ok), 'recovery' if ok else 'front_trial_quarantine')
            print('W168_PRIVATE_EVIDENCE_PUBLISHED_' + ('REVIEW_REQUIRED' if ok else 'QUARANTINED'), flush=True)
    except SystemExit:
        raise
    except Exception:
        print('W168_BLOCKED_AT_' + r.STAGE, flush=True)
        raise SystemExit(1) from None
