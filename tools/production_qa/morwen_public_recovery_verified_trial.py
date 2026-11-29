"""Read-only successor trial archive validator; no dispatch, GUI or write API.
Caller supplies reviewed immutable pin, uses existing identity/private/fence guards.
"""
import hashlib
import io
import json
import re
import stat
import zipfile

CAP = 64 * 1024 * 1024
NAMES = {'meta.json', 'v1model/meta.json', 'v1model/data.bin', 'thumbnails/thumbnail.jpg'}
DIGEST = re.compile(r'[0-9a-f]{64}\Z')

def require(ok):
    if not ok:
        raise ValueError('successor archive blocked')

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def unique_json(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            require(k not in out)
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs)

def inventory(z, *, nested=False):
    rows = z.infolist()
    names = [i.filename for i in rows]
    require(0 < len(rows) <= 200 and len(set(names)) == len(rows))
    require(sum(i.file_size for i in rows) <= CAP)
    for i in rows:
        mode = stat.S_IFMT(i.external_attr >> 16)
        require(not i.is_dir() and not i.flag_bits & 1 and mode in (0, stat.S_IFREG))
        require(not '\\' in i.filename and all(p not in ('', '.', '..') for p in i.filename.split('/')))
        require(nested or '/' not in i.filename)
    require(z.testzip() is None)
    return set(names)

def verify(raw, pin):
    """Verify existing W128-style preserved trial bytes, never extract to disk."""
    require(type(raw) is bytes and type(pin['size']) is int and 0 < pin['size'] <= CAP)
    require(len(raw) == pin['size'] and sha(raw) == pin['archive_sha256'])
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = inventory(z)
        require({'candidate.vroid', 'native-receipt.json', 'receipt.json', 'SHA256SUMS.json'} <= names)
        manifest = unique_json(z.read('SHA256SUMS.json'))
        require(isinstance(manifest, dict) and set(manifest) == names - {'SHA256SUMS.json'})
        require(len(manifest) == pin['manifest_count'])
        require(all(isinstance(v, str) and DIGEST.fullmatch(v) and sha(z.read(k)) == v for k, v in manifest.items()))
        rec = unique_json(z.read('receipt.json'))
        native_rec = unique_json(z.read('native-receipt.json'))
        require(rec.get('status') == 'ISOLATED_NATIVE_CANDIDATE_NOT_ADOPTED' and rec.get('trial') == 'W128_NEW_INDEPENDENT_GUIDE')
        require(str(rec.get('public_run_id')) == str(pin['run_id']) and rec.get('source_sha256') == pin['source_sha256'])
        require(rec.get('candidate_sha256') == native_rec.get('candidate_sha256') == pin['native_sha256'])
        require(native_rec.get('status') == 'NEW_INDEPENDENT_GUIDE_SAVED_REOPENED_NOT_ADOPTED' and native_rec.get('save_reopen') is True)
        require(native_rec.get('source_sha256') == pin['source_sha256'] and pin['native_sha256'] != pin['source_sha256'])
        require(native_rec.get('groups') == ['Freehand Group 1', 'Freehand Group 2'])
        shots = native_rec.get('screenshots')
        required = {'W128-g2-brush.png', 'W128-reopened-front.png', 'W128-reopened-oblique.png', 'W128-reopened-g2.png'}
        require(isinstance(shots, dict) and 8 <= len(shots) <= 80 and required <= set(shots))
        for k, v in shots.items():
            require(k in manifest and v == manifest[k] and z.read(k).startswith(b'\x89PNG\r\n\x1a\n'))
        native = z.read('candidate.vroid')
    require(sha(native) == pin['native_sha256'])
    with zipfile.ZipFile(io.BytesIO(native)) as z:
        require(inventory(z, nested=True) == NAMES and bool(z.read('v1model/data.bin')))
    return native

def fetch_verified(api, env, pin):
    """Use only existing private read transport and existing exclusion checks."""
    import morwen_public_recovery as r
    r.identity(env)
    token = env['DEST_TOKEN']
    r.private(api, token)
    r.check_active(api, token, env['GH_TOKEN'], env['GITHUB_RUN_ID'])
    owner = api(env['GH_TOKEN'], 'GET', 'https://api.github.com/repos/' + r.ORIGIN + '/git/ref/heads/feature/morwen-artdirected-sculpt-20261119')
    require(owner.get('ref') == 'refs/heads/feature/morwen-artdirected-sculpt-20261119' and owner.get('object', {}).get('sha') == pin['owner_head'])
    require(type(pin['asset_id']) is int and pin['asset_id'] > 0 and type(pin['size']) is int and 0 < pin['size'] <= CAP)
    url = r.BASE + '/releases/assets/' + str(pin['asset_id'])
    m = api(token, 'GET', url)
    require(m.get('id') == pin['asset_id'] and m.get('name') == 'Morwen-native-front-trial.zip' and m.get('size') == pin['size'] and m.get('state') == 'uploaded' and m.get('digest') == 'sha256:' + pin['archive_sha256'])
    raw = api(token, 'GET', url, binary=True, limit=pin['size'])
    return verify(raw, pin)
