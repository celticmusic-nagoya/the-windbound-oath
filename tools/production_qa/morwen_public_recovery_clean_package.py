"""Package a fresh, isolated VRoid document after actual GUI save/reopen.

Pure local validation; never restores legacy inputs, launches jobs, writes refs,
changes permissions, or transmits files. The reviewed existing worker must check
its live writer fence and use the existing private transport separately.
"""
import hashlib
import io
import json
import re
import stat
import struct
import zipfile
import zlib
from pathlib import Path

CAP = 64 * 1024 * 1024
MODEL_CAP = 32 * 1024 * 1024
PNG_CAP = 8 * 1024 * 1024
NAMES = {'meta.json', 'v1model/meta.json', 'v1model/data.bin', 'thumbnails/thumbnail.jpg'}
STAGES = ('clean-home-ready', 'clean-base-choice', 'clean-new-editor', 'clean-save-menu',
          'clean-save-dialog', 'clean-saved-editor', 'clean-reopen-menu', 'clean-reopen-home',
          'clean-open-dialog', 'clean-open-selected', 'clean-reopened-editor')
STATUS = 'FRESH_STANDARD_NATIVE_SAVED_REOPENED_REVIEW_REQUIRED'


def need(ok, label):
    if not ok:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_json(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'duplicate JSON key')
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs)


def read_regular(path, limit):
    path = Path(path)
    need(not path.is_symlink() and path.is_file(), 'missing or non-regular file')
    need(0 < path.stat().st_size <= limit, 'file size')
    with path.open('rb') as f:
        raw = f.read(limit + 1)
    need(0 < len(raw) <= limit, 'read size')
    return raw


def native_members(raw):
    need(0 < len(raw) <= MODEL_CAP, 'native size')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info = z.infolist()
        need(len(info) == 4 and set(z.namelist()) == NAMES, 'native entry inventory')
        need(sum(x.file_size for x in info) <= CAP and all(not x.flag_bits & 1 and not x.is_dir() and not stat.S_ISLNK(x.external_attr >> 16) for x in info), 'native entry bounds')
        need(z.testzip() is None, 'native CRC')
        meta = unique_json(z.read('meta.json'))
        need([meta[k] for k in ('vroidVersionMajor', 'vroidVersionMinor', 'vroidVersionPatch')] == [2, 16, 0], 'native version')
        need(z.getinfo('v1model/data.bin').file_size > 0, 'empty model')
        return {n: sha(z.read(n)) for n in sorted(NAMES)}


def png_evidence(raw):
    # Validate bounded chunk structure and CRC; not an art judgment or pixel decode.
    need(33 <= len(raw) <= PNG_CAP and raw.startswith(b'\x89PNG\r\n\x1a\n'), 'PNG header')
    pos, first, idat = 8, True, False
    while pos + 12 <= len(raw):
        length, typ = struct.unpack_from('>I4s', raw, pos)
        end = pos + 12 + length
        need(end <= len(raw), 'PNG chunk length')
        data = raw[pos + 8:end - 4]
        need(zlib.crc32(typ + data) & 0xffffffff == struct.unpack_from('>I', raw, end - 4)[0], 'PNG CRC')
        if first:
            need(typ == b'IHDR' and length == 13 and struct.unpack_from('>II', data) == (1024, 768), 'PNG display size')
            first = False
        else:
            need(typ != b'IHDR', 'duplicate IHDR')
        if typ == b'IDAT':
            idat = True
        if typ == b'IEND':
            need(length == 0 and end == len(raw) and idat, 'PNG end')
            return
        pos = end
    raise ValueError('missing PNG end')


def pack(root, document, run_id, revision):
    root = Path(root)
    ev = root / 'evidence'
    need(root.is_dir() and not root.is_symlink() and ev.is_dir() and not ev.is_symlink(), 'isolated evidence directory')
    need(re.fullmatch(r'[1-9][0-9]{0,19}', run_id) and re.fullmatch(r'[0-9a-f]{40}', revision), 'run identity')
    status = read_regular(ev / 'clean-start-status.txt', 1024).decode().strip()
    need(status == STATUS, 'save/reopen status')
    raw = read_regular(ev / 'model.vroid', MODEL_CAP)
    need(raw == read_regular(document, MODEL_CAP), 'saved native readback mismatch')
    members = native_members(raw)
    manifest = unique_json(read_regular(ev / 'new-native.json', 16384))
    need(manifest == {'sha256': sha(raw), 'members': members, 'status': 'FRESH_SAVE_REOPEN_PENDING'}, 'save manifest mismatch')
    texts = {}
    out = {'Morwen-clean-standard-not-adopted.vroid': raw}
    for name in STAGES:
        shot = read_regular(ev / (name + '.png'), PNG_CAP)
        png_evidence(shot)
        txt = read_regular(ev / (name + '.txt'), 65536)
        texts[name] = txt.decode('utf-8')
        out[name + '.png'] = shot
        out[name + '.txt'] = txt
    for name, anchors in {'clean-home-ready': ('New',), 'clean-base-choice': ('Select a base to start with', 'Fem'), 'clean-new-editor': ('Untitled*', 'Face Sets'), 'clean-save-dialog': ('Save As:', 'Documents', 'model'), 'clean-saved-editor': ('model.vroid',), 'clean-reopen-home': ('Recently Edited', 'Open'), 'clean-open-selected': ('model.vroid', 'Cancel'), 'clean-reopened-editor': ('model.vroid', 'Face Sets')}.items():
        need(all(a in texts[name] for a in anchors), 'missing stage anchor: ' + name)
    need(any(x in texts['clean-home-ready'] for x in ('Sample Models', 'Recently Edited')), 'missing home anchor')
    for name in ('clean-saved-editor', 'clean-reopened-editor'):
        need('model.vroid*' not in texts[name] and 'Cancel' not in texts[name], 'dirty or modal editor')
    # Guard evidence of imported inputs: this package has no legacy model entries.
    # Source-free execution itself must be established independently from job logs.
    receipt = dict(status=STATUS, native_sha256=sha(raw), native_members=members,
                   run_id=run_id, revision=revision, source_native=None,
                   formal_adoption=False, art_qa='NOT_RUN',
                   limitations=['Standard new document only; custom character authoring not certified.',
                                'Screenshot structure/CRC checked, not independent visual QA.',
                                'Existing writer fence and actual source-free GUI run must be verified separately.'])
    out['receipt.json'] = json.dumps(receipt, sort_keys=True).encode()
    out['SHA256SUMS.json'] = json.dumps({n: sha(v) for n, v in out.items()}, sort_keys=True).encode()
    need(sum(map(len, out.values())) <= CAP - 65536, 'package bounds')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_STORED) as z:
        for name in sorted(out):
            i = zipfile.ZipInfo(name)
            i.external_attr = 0o100600 << 16
            z.writestr(i, out[name])
    data = buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        need(len(data) <= CAP and z.testzip() is None and set(z.namelist()) == set(out) and all(z.read(n) == v for n, v in out.items()), 'package readback')
    return data
