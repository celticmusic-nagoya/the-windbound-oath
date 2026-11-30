"""W170: VRoid 2.16.0 reopen, views, in-app save and saved-copy reopen of the private W170 new-custom hair work copy (all legacy hair groups replaced).

Restores exact pinned bytes from a private Git blob (no public bytes), hands the file to the
existing qualified read-only startup, then packages fresh screenshots as private evidence.
No save, no writer transfer, no adoption. Failure evidence is quarantined privately.
"""
import base64, hashlib, io, json, os, sys, zipfile
from pathlib import Path

import morwen_public_recovery as r
import morwen_public_recovery_successor as s

BLOB = 'd51c69f61b44d6bfbf1ad054fa8fd0c59174fc21'
NATIVE_SHA = '26f483c0cd7c73ce049e91687e75f20d0180de2778ee18eea9377af4b3a2a3a9'
NATIVE_BYTES = 6221652
PARENT_SHA = '769f616f6ce2c7c6b279f6645bd08ee3b986e20548971ad581e666bc930b4218'
NAMES = {'meta.json', 'v1model/meta.json', 'v1model/data.bin', 'thumbnails/thumbnail.jpg'}
EXTRA = ('save-before', 'save-shortcut', 'save-menu', 'save-menu-result', 'W170-save-abort', 'reopen-menu',
         'checkpoint-open-dialog', 'checkpoint-open-selected', 'checkpoint-reopened',
         'W170-reopened-head-front', 'W170-reopened-head-oblique', 'W170-reopened-head-profile')
VIEWS = ('W170-art-front', 'W170-art-oblique', 'W170-art-profile', 'W170-art-top', 'W170-head-front', 'W170-head-oblique', 'W170-head-profile', 'W170-head-back')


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
    r.stage('W170_GATE'); s.gate(api, env)
    r.stage('W170_BLOB')
    m = api(env['DEST_TOKEN'], 'GET', r.BASE + '/git/blobs/' + BLOB, limit=16 * 1024 * 1024)
    r.require(m.get('sha') == BLOB and m.get('encoding') == 'base64' and m.get('size') == NATIVE_BYTES)
    raw = check_native(base64.b64decode(''.join(m['content'].split()), validate=True))
    dest = Path(env['RUNNER_TEMP']) / 'Morwen-resume.vroid'
    r.require(not dest.exists() and not dest.is_symlink())
    with dest.open('xb') as f:
        f.write(raw)
    dest.chmod(0o400)
    r.stage('W170_BYTES_VERIFIED')


def package(root, env, ok):
    ev = root / 'evidence'
    out = {}
    for name in ('resumed-editor',) + VIEWS + EXTRA:
        p = ev / (name + '.png')
        if p.is_file() and not p.is_symlink():
            b = p.read_bytes()
            if b.startswith(b'\x89PNG\r\n\x1a\n') and len(b) < 8 * 1024 * 1024:
                out[name + '.png'] = b
        t = ev / (name + '.txt')
        if t.is_file() and not t.is_symlink() and t.stat().st_size < 65536:
            out[name + '.txt'] = t.read_bytes()
    for name in ('saved-diff.txt', 'model-sha256.txt', 'W170-save-status.txt', 'reopen-status.txt', 'recovery-result.txt', 'W170-crash-index.txt', 'W170-crash-report.txt', 'W170-player-log.txt'):
        p = ev / name
        if p.is_file() and not p.is_symlink() and p.stat().st_size <= 400000:
            out[name] = p.read_bytes()
    src = Path(env['RUNNER_TEMP']) / 'Morwen-resume.vroid'
    unchanged = src.is_file() and r.sha(src.read_bytes()) == NATIVE_SHA
    saved = ev / 'model.vroid'; saved_sha = None
    if saved.is_file() and not saved.is_symlink() and 0 < saved.stat().st_size < 32 * 1024 * 1024:
        b = saved.read_bytes()
        if b[:2] == b'PK':
            out['W170-vroid-saved.vroid'] = b; saved_sha = r.sha(b)
    status_file = ev / 'W170-save-status.txt'
    save_status = status_file.read_text().strip()[:200] if status_file.is_file() else 'NOT_RUN'
    out['receipt.json'] = json.dumps(dict(
        status='W170_WORKCOPY_READONLY_REOPEN_REVIEW_REQUIRED_NOT_ADOPTED' if ok else 'W170_WORKCOPY_REOPEN_FAILED_QUARANTINED',
        native_sha256=NATIVE_SHA, parent_native_sha256=PARENT_SHA, private_blob=BLOB, source_unchanged=unchanged,
        public_run_id=env['GITHUB_RUN_ID'], views=[v for v in VIEWS + EXTRA if v + '.png' in out],
        vroid_saved_sha256=saved_sha, save_status=save_status,
        limitations=['Input work copy is never modified; the in-app save writes a separate Documents copy that is reopened as Morwen-c1. No writer transfer or adoption.',
                     'Screenshots need art review against W169 views; same shortcut sequence plus head close-ups, not pixel-registered.',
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
        (root / 'evidence' / 'W170-art-front.png').write_bytes(b'\x89PNG\r\n\x1a\nabc')
        (root / 'evidence' / 'reopen-status.txt').write_text('X')
        z = zipfile.ZipFile(io.BytesIO(package(root, {'RUNNER_TEMP': d, 'GITHUB_RUN_ID': '1'}, False)))
        names = set(z.namelist())
        assert {'W170-art-front.png', 'reopen-status.txt', 'receipt.json', 'SHA256SUMS.json'} <= names
        rec = json.loads(z.read('receipt.json'))
        assert rec['status'].endswith('QUARANTINED') and rec['views'] == ['W170-art-front'] and rec['source_unchanged'] is False
    print('W170_SELFTEST_PASS')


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
            r.stage('W170_PUBLISH')
            r.publish_private(request, env, package(root, env, ok), 'recovery' if ok else 'front_trial_quarantine')
            print('W170_PRIVATE_EVIDENCE_PUBLISHED_' + ('REVIEW_REQUIRED' if ok else 'QUARANTINED'), flush=True)
    except SystemExit:
        raise
    except Exception:
        print('W170_BLOCKED_AT_' + r.STAGE, flush=True)
        raise SystemExit(1) from None
