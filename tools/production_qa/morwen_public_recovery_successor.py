"""W138: bounded successor restore; reuse signed read-only startup and private transport."""
import io
import json
import os
import sys
import zipfile
from pathlib import Path

import morwen_public_recovery as r
import morwen_public_front_trial as ft
import morwen_public_recovery_verified_trial as v

# Opaque immutable private Git blob locator; no protected payload in public Git.
PIN_BLOB = 'edbc989cee705da239c088f00068c2bcb98ca412'
VIEWS = ('W128-g2-view-oblique.png', 'W128-g2-view-profile.png', 'W128-g2-view-top.png',
         'W128-art-front.png', 'W128-art-profile.png', 'W128-art-top.png')

def gate(api, env):
    r.identity(env)
    r.private(api, env['DEST_TOKEN'])
    r.check_active(api, env['DEST_TOKEN'], env['GH_TOKEN'], env['GITHUB_RUN_ID'])

def pin_bytes(api, env):
    raw = ft.pinned_blob(api, env['DEST_TOKEN'], 'reviewed successor pin', PIN_BLOB)
    p = v.unique_json(raw)
    r.require(p.get('status') == 'OWNER_REPORTED_PIN_NOT_INDEPENDENTLY_READ_BACK')
    return raw, p

def prepare(api, env, root):
    r.stage('SUCCESSOR_PIN'); gate(api, env)
    pin_raw, pin = pin_bytes(api, env)
    captured = []
    def read_only(token, method, url, **kw):
        r.require(method == 'GET')
        data = api(token, method, url, **kw)
        if kw.get('binary'):
            r.require(not captured)
            captured.append(data)
        return data
    r.stage('SUCCESSOR_EXACT_SOURCE')
    native = v.fetch_verified(read_only, env, pin)
    r.require(len(captured) == 1)
    with zipfile.ZipFile(io.BytesIO(captured[0])) as z:
        r.require(set(VIEWS) <= set(z.namelist()))
        for name in VIEWS:
            r.require(z.read(name).startswith(b'\x89PNG\r\n\x1a\n'))
    paths = (root/'source.zip', root/'pin.json', Path(env['RUNNER_TEMP'])/'Morwen-resume.vroid')
    r.require(all(not p.exists() and not p.is_symlink() for p in paths))
    for p, raw in zip(paths, (captured[0], pin_raw, native)):
        ft.put(p, raw)
        p.chmod(0o400)
    r.stage('SUCCESSOR_BYTES_VERIFIED')

def evidence(root, env):
    pin_raw = (root/'pin.json').read_bytes()
    r.require(ft.git_sha(pin_raw) == PIN_BLOB)
    pin = v.unique_json(pin_raw)
    raw = (root/'source.zip').read_bytes()
    native = v.verify(raw, pin)
    ev = root/'evidence'
    copies = (Path(env['RUNNER_TEMP'])/'Morwen-resume.vroid', ev/'input-model.vroid',
              Path(env['HOME'])/'Documents/Morwen-resume.vroid')
    r.require(all(p.is_file() and not p.is_symlink() and p.read_bytes() == native for p in copies))
    r.require((ev/'recovery-result.txt').read_text().strip() == 'REOPENED_READONLY_SOURCE_UNCHANGED')
    title = (ev/'resumed-editor.txt').read_text()
    r.require('Morwen-resume.vroid' in title and 'Morwen-resume.vroid*' not in title)
    shot = (ev/'resumed-editor.png').read_bytes()
    r.require(16 <= len(shot) < 8*1024*1024 and shot.startswith(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'))
    out = {'reopened-editor.png': shot}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for name in VIEWS:
            out[name] = z.read(name)
    out['receipt.json'] = json.dumps(dict(status='SUCCESSOR_READONLY_REOPEN_VERIFIED_NOT_ADOPTED',
        source_release_asset_id=pin['asset_id'], source_archive_sha256=pin['archive_sha256'],
        source_native_sha256=pin['native_sha256'], source_run_id=pin['run_id'],
        public_run_id=env['GITHUB_RUN_ID'], original_source_preserved=True,
        prior_view_origin='verified source archive; not fresh captures',
        fresh_reopened_screenshot='reopened-editor.png', scalp_registration='NOT_RUN'), sort_keys=True).encode()
    out['SHA256SUMS.json'] = json.dumps({k:r.sha(x) for k,x in out.items()}, sort_keys=True).encode()
    return out

def fence(api, env, root):
    gate(api, env)
    pin_raw, pin = pin_bytes(api, env)
    r.require(pin_raw == (root/'pin.json').read_bytes())
    owner = api(env['GH_TOKEN'], 'GET', 'https://api.github.com/repos/'+r.ORIGIN+'/git/ref/heads/feature/morwen-artdirected-sculpt-20261119')
    r.require(owner.get('ref') == 'refs/heads/feature/morwen-artdirected-sculpt-20261119' and owner.get('object',{}).get('sha') == pin['owner_head'])
    r.require(v.sha((Path(env['RUNNER_TEMP'])/'Morwen-resume.vroid').read_bytes()) == pin['native_sha256'])


def preserve(api, env, root):
    r.stage('SUCCESSOR_POST_REOPEN'); fence(api, env, root)
    members = evidence(root, env)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_STORED) as z:
        for name, raw in members.items():
            info = zipfile.ZipInfo(name); info.external_attr = 0o100600 << 16
            z.writestr(info, raw)
    raw = buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        r.verify_inventory(z); r.require(all(z.read(k)==x for k,x in members.items()))
    r.publish_private(api, env, raw, 'recovery')

def main():
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'private-preservation'))
    from release_transport import request
    env = os.environ.copy(); root = Path(env['RUNNER_TEMP'])/'morwen-private-recovery'
    r.require(root.is_dir() and not root.is_symlink() and root.stat().st_mode & 0o077 == 0)
    r.require(len(sys.argv)==2 and sys.argv[1] in ('prepare','fence','preserve'))
    {'prepare':prepare,'fence':fence,'preserve':preserve}[sys.argv[1]](request,env,root)

if __name__ == '__main__':
    try: main()
    except Exception as exc:
        code=getattr(exc,'status',0)
        print('SUCCESSOR_BLOCKED_AT_'+r.STAGE+('_HTTP_'+str(code) if type(code) is int and 400<=code<=599 else ''),flush=True)
        raise SystemExit(1) from None
