"""W141: read-only successor provenance delta, not an export authorization."""
import collections
import io
import json
import os
import struct
import sys
import zipfile
import zlib
from pathlib import Path
import morwen_public_recovery as r
import morwen_public_recovery_successor as s
import morwen_public_recovery_verified_trial as v

PARENT_ASSET = 804317484
PARENT_BYTES = 14065998
PARENT_ARCHIVE_SHA = '07651177bdc4fe09d95efadc87691a6aa9c6d92c39ae26946c60100c23fd37ea'
PNG = b'\x89PNG\r\n\x1a\n'

def png_inventory(raw):
    """Find CRC-valid embedded PNG streams only; no claim about other image encodings."""
    pos = 0
    hashes = collections.Counter()
    rejected = 0
    while True:
        start = raw.find(PNG, pos)
        if start < 0:
            break
        pos = start + len(PNG)
        end = pos
        chunks = 0
        while end + 12 <= len(raw) and chunks < 100000:
            n, typ = struct.unpack_from('>I4s', raw, end)
            if n > r.CAP or end + 12 + n > len(raw):
                break
            if chunks == 0 and (typ != b'IHDR' or n != 13):
                break
            if any(not (65 <= c <= 90 or 97 <= c <= 122) for c in typ):
                break
            crc = struct.unpack_from('>I', raw, end + 8 + n)[0]
            if zlib.crc32(memoryview(raw)[end+4:end+8+n]) != crc:
                break
            end += 12 + n
            chunks += 1
            if typ == b'IEND' and n == 0:
                hashes[r.sha(raw[start:end])] += 1
                pos = end
                break
        else:
            rejected += 1
            continue
        if pos != end or chunks == 0:
            rejected += 1
    return hashes, rejected

def varint(raw, p):
    value = 0
    for k in range(10):
        if p >= len(raw):
            raise ValueError('truncated varint')
        b = raw[p]; p += 1
        if k == 9 and b > 1:
            raise ValueError('overflow')
        value |= (b & 127) << (7*k)
        if b < 128:
            return value, p
    raise ValueError('overflow')

def wire_records(raw):
    """Schema-agnostic top-level protobuf wire hypothesis; not official VRoid schema."""
    p = 0
    out = collections.Counter()
    count = 0
    while p < len(raw):
        start = p
        tag, p = varint(raw, p)
        field, typ = tag >> 3, tag & 7
        if not 0 < field < (1 << 29):
            raise ValueError('invalid tag')
        if typ == 0:
            _, p = varint(raw, p)
        elif typ == 1:
            p += 8
        elif typ == 2:
            n, p = varint(raw, p); p += n
        elif typ == 5:
            p += 4
        else:
            raise ValueError('unsupported wire type')
        if p > len(raw):
            raise ValueError('truncated record')
        count += 1
        if count > 100000:
            raise ValueError('record cap')
        out[(field, typ, r.sha(raw[start:p]))] += 1
    return out

def compare(parent, candidate):
    def unpack(raw):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            r.require(v.inventory(z, nested=True) == v.NAMES)
            return {n:z.read(n) for n in sorted(v.NAMES)}
    a,b = unpack(parent),unpack(candidate)
    x,y = a['v1model/data.bin'],b['v1model/data.bin']
    old,old_bad = png_inventory(x)
    new,new_bad = png_inventory(y)
    rows = {name:dict(parent_sha256=r.sha(a[name]),candidate_sha256=r.sha(b[name]),
                      byte_equal=a[name]==b[name],parent_bytes=len(a[name]),candidate_bytes=len(b[name])) for name in a}
    try:
        ar,br = wire_records(x),wire_records(y)
        wire = dict(status='PARSED_SCHEMA_AGNOSTIC',parent_count=sum(ar.values()),candidate_count=sum(br.values()),
                    identical_multiset_records=sum((ar&br).values()),removed_records=sum((ar-br).values()),
                    added_records=sum((br-ar).values()))
    except ValueError:
        wire = dict(status='UNRECOGNIZED_OR_UNSUPPORTED_WIRE_FORMAT')
    return dict(schema='morwen_w141_source_delta_v1',status='READONLY_PROVENANCE_EVIDENCE_NOT_EXPORT_APPROVAL',
                parent_sha256=r.sha(parent),candidate_sha256=r.sha(candidate),members=rows,
                embedded_png=dict(parent_count=sum(old.values()),candidate_count=sum(new.values()),
                    shared_count=sum((old&new).values()),added_hashes=sorted((new-old).elements()),
                    removed_hashes=sorted((old-new).elements()),new_unique_hashes=sorted(set(new)-set(old)),
                    parent_invalid_signature_count=old_bad,candidate_invalid_signature_count=new_bad),
                wire=wire,limitations=['PNG scan is not an exhaustive material inventory or license review',
                   'wire fingerprint does not identify semantic fields or world-space coordinates',
                   'only W108 to W133b delta, not full lineage from older M01 export',
                   'export profile, rights, native mesh, D4 remain unqualified'],
                vrm_export='NOT_RUN',license_review='HOLD_SOURCE_BOUND_REVIEW_REQUIRED')

def fetch_parent(api, env):
    token=env['DEST_TOKEN'];url=r.BASE+'/releases/assets/'+str(PARENT_ASSET)
    m=api(token,'GET',url)
    r.require(m.get('id')==PARENT_ASSET and m.get('name')=='Morwen-native-recovery.zip'
              and m.get('size')==PARENT_BYTES and m.get('digest')=='sha256:'+PARENT_ARCHIVE_SHA and m.get('state')=='uploaded')
    raw=api(token,'GET',url,binary=True,limit=PARENT_BYTES)
    r.require(len(raw)==PARENT_BYTES and r.sha(raw)==PARENT_ARCHIVE_SHA)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        r.verify_inventory(z)
        names=set(z.namelist())
        r.require(names=={'W108-original.zip','reopened-editor.png','receipt.json','SHA256SUMS.json'})
        m=v.unique_json(z.read('SHA256SUMS.json'))
        r.require(set(m)==names-{'SHA256SUMS.json'} and all(r.sha(z.read(n))==h for n,h in m.items()))
        receipt=v.unique_json(z.read('receipt.json'))
        r.require(receipt.get('status')=='READONLY_REOPEN_VERIFIED_NOT_ADOPTED' and receipt.get('source_sha256')==r.NATIVE_SHA
                  and receipt.get('source_archive_sha256')==r.ARCHIVE_SHA and str(receipt.get('public_run_id'))=='46139309085')
        return r.extract(z.read('W108-original.zip'))

def run(api, env, root):
    r.stage('SOURCE_DELTA_FENCE');s.fence(api,env,root)
    pin=v.unique_json((root/'pin.json').read_bytes())
    native=v.verify((root/'source.zip').read_bytes(),pin)
    r.require(pin['source_sha256']==r.NATIVE_SHA and native==(Path(env['RUNNER_TEMP'])/'Morwen-resume.vroid').read_bytes())
    r.stage('SOURCE_DELTA_PARENT');parent=fetch_parent(api,env)
    r.stage('SOURCE_DELTA_COMPARE');report=compare(parent,native)
    report.update(parent_asset=PARENT_ASSET,candidate_asset=pin['asset_id'],run_id=env['GITHUB_RUN_ID'])
    data=json.dumps(report,sort_keys=True,indent=2).encode()
    members={'source-delta.json':data,'SHA256SUMS.json':json.dumps({'source-delta.json':r.sha(data)}).encode()}
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as z:
        for name,data in members.items():
            info=zipfile.ZipInfo(name);info.external_attr=0o100600<<16;z.writestr(info,data)
    raw=buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        r.verify_inventory(z);r.require(all(z.read(k)==x for k,x in members.items()))
    s.fence(api,env,root)
    r.publish_private(api,env,raw,'recovery')
    # Sanitized QA flags only; no native identifiers, hashes, counts or private bytes.
    png=report['embedded_png']
    print('SOURCE_DELTA_PNG_CHANGE_PRESENT' if png['added_hashes'] or png['removed_hashes'] else 'SOURCE_DELTA_PNG_MULTISET_EQUAL',flush=True)
    print('SOURCE_DELTA_PNG_SIGNATURE_HOLD' if png['parent_invalid_signature_count'] or png['candidate_invalid_signature_count'] else 'SOURCE_DELTA_PNG_SIGNATURE_SCAN_COMPLETE',flush=True)
    print('SOURCE_DELTA_WIRE_PARSED' if report['wire']['status']=='PARSED_SCHEMA_AGNOSTIC' else 'SOURCE_DELTA_WIRE_HOLD',flush=True)
    print('SOURCE_DELTA_PRIVATE_PRESERVED_NOT_EXPORT_APPROVAL',flush=True)

if __name__=='__main__':
    try:
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'private-preservation'))
        from release_transport import request
        env=os.environ.copy();root=Path(env['RUNNER_TEMP'])/'morwen-private-recovery'
        r.require(root.is_dir() and not root.is_symlink() and root.stat().st_mode&0o077==0)
        run(request,env,root)
    except Exception:
        print('SOURCE_DELTA_BLOCKED_AT_'+r.STAGE,flush=True)
        raise SystemExit(1) from None
