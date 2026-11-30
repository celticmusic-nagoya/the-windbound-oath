"""Read-only protected non-hair lineage comparison, using existing scoped transport.
No VRM export, no native write, no public payloads. Private pin is immutable.
"""
import base64, collections, io, json, os, sys, zipfile
from pathlib import Path
import morwen_public_recovery as r
import morwen_public_recovery_successor as s
import morwen_public_recovery_verified_trial as v
import morwen_public_recovery_source_delta as d
import morwen_public_recovery_hair_records as h
import morwen_public_front_trial as ft
import morwen_w171_workcopy as w

PIN_BLOB = 'd9bc3638a8b5b1b74f6312f97f6570ded73292e5'

def protected(data):
    top=h.parse(data)
    r.require(collections.Counter(f for f,t,x in top)=={1:1,2:1,3:1,4:52,5:40,6:1})
    seen=collections.Counter(); keep=[]
    for f,t,x in top:
        r.require(t==2)
        name=h.txt(h.one(x,2)) if f in (4,5) else 'top_'+str(f)
        if f==4 and name in (h.FRONT,h.BACK):
            seen[name]+=1
        else:
            keep.append((f,name,r.sha(x)))
    r.require(seen=={h.FRONT:1,h.BACK:1} and len(keep)==94)
    return keep

def verify_evidence(raw,p):
    r.require(len(raw)==p['evidence_bytes'] and r.sha(raw)==p['evidence_sha256'])
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=v.inventory(z)
        manifest=v.unique_json(z.read('SHA256SUMS.json'))
        r.require(set(manifest)==names-{'SHA256SUMS.json'} and all(r.sha(z.read(k))==x for k,x in manifest.items()))
        rec=v.unique_json(z.read('receipt.json'))
        r.require(rec.get('status')=='W171_WORKCOPY_READONLY_REOPEN_REVIEW_REQUIRED_NOT_ADOPTED')
        r.require(rec.get('native_sha256')==p['native_sha256'] and rec.get('private_blob')==p['blob'] and str(rec.get('public_run_id'))==p['run'] and rec.get('source_unchanged') is True)
        r.require(set(rec.get('views',[]))==set(w.VIEWS) and all(z.read(x+'.png').startswith(b'\x89PNG\r\n\x1a\n') for x in w.VIEWS))
        return len(manifest)

def compare(parent,candidate):
    report=d.compare(parent,candidate)
    with zipfile.ZipFile(io.BytesIO(parent)) as a,zipfile.ZipFile(io.BytesIO(candidate)) as b:
        x=protected(a.read('v1model/data.bin')); y=protected(b.read('v1model/data.bin'))
    ac,bc=collections.Counter(x),collections.Counter(y)
    png=report['embedded_png']
    report.update(schema='morwen_reset08_lineage_v1',status='READ_ONLY_LINEAGE_NOT_EXPORT_APPROVAL',
        protected_records={'parent_count':len(x),'candidate_count':len(y),'equal_multiset':ac==bc,'equal_order':x==y,
            'removed':[list(k) for k in sorted((ac-bc).elements())],
            'added':[list(k) for k in sorted((bc-ac).elements())]},
        embedded_png_multiset_equal=not (png['added_hashes'] or png['removed_hashes']),
        exclusions=['only top-level HairFront and HairBack categories; no other records excluded'],
        limitations=['inferred wire layout only; exact byte equality is not mesh extraction or complete rights proof',
            'changed protected records, if any, require semantic review; no auto-normalization',
            'no VRM export, native edit, D4 or asset adoption'],
        license_review='HOLD_SOURCE_BOUND_REVIEW_REQUIRED',vrm_export='NOT_RUN')
    return report

def run(api,env):
    r.stage('RESET08_GATE');s.gate(api,env)
    token=env['DEST_TOKEN']
    pin=v.unique_json(ft.pinned_blob(api,token,'reviewed reset lineage pin',PIN_BLOB))
    r.require(pin['status']=='READ_ONLY_LINEAGE_PIN_NOT_EXPORT_APPROVAL' and pin['export_authorized'] is False and pin['parent']['pin_blob']==s.PIN_BLOB)
    p=pin['candidate']
    r.require(p['native_sha256']==w.NATIVE_SHA and p['blob']==w.BLOB and p['native_bytes']==w.NATIVE_BYTES)
    r.stage('RESET08_SOURCE')
    _,oldpin=s.pin_bytes(api,env)
    r.require(oldpin['native_sha256']==pin['parent']['native_sha256'] and oldpin['owner_head']==pin['owner_head'])
    parent=v.fetch_verified(api,env,oldpin)
    m=api(token,'GET',r.BASE+'/git/blobs/'+p['blob'],limit=16*1024*1024)
    r.require(m.get('sha')==p['blob'] and m.get('encoding')=='base64' and m.get('size')==p['native_bytes'])
    candidate=w.check_native(base64.b64decode(''.join(m['content'].split()),validate=True))
    r.stage('RESET08_REOPEN_EVIDENCE')
    url=r.BASE+'/releases/assets/'+str(p['evidence_asset'])
    m=api(token,'GET',url)
    r.require(m.get('id')==p['evidence_asset'] and m.get('name')=='Morwen-native-recovery.zip' and m.get('size')==p['evidence_bytes'] and m.get('digest')=='sha256:'+p['evidence_sha256'] and m.get('state')=='uploaded')
    evidence=api(token,'GET',url,binary=True,limit=p['evidence_bytes'])
    count=verify_evidence(evidence,p)
    r.stage('RESET08_COMPARE')
    report=compare(parent,candidate)
    r.require(report==compare(parent,candidate))
    report.update(evidence_manifest_count=count,reopen_evidence_verified=True,run_id=env['GITHUB_RUN_ID'],pin_blob=PIN_BLOB)
    data=json.dumps(report,sort_keys=True,indent=2,allow_nan=False).encode()
    members={'lineage.json':data,'SHA256SUMS.json':json.dumps({'lineage.json':r.sha(data)}).encode()}
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as z:
        for name,raw in members.items():
            info=zipfile.ZipInfo(name);info.external_attr=0o100600<<16;z.writestr(info,raw)
    raw=buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        r.verify_inventory(z);r.require(all(z.read(k)==x for k,x in members.items()))
    r.stage('RESET08_POST_GATE');s.gate(api,env)
    owner=api(env['GH_TOKEN'],'GET','https://api.github.com/repos/'+r.ORIGIN+'/git/ref/heads/feature/morwen-artdirected-sculpt-20261119')
    r.require(owner.get('ref')=='refs/heads/feature/morwen-artdirected-sculpt-20261119' and owner.get('object',{}).get('sha')==pin['owner_head'])
    r.publish_private(api,env,raw,'recovery')
    print('RESET08_PROTECTED_EQUAL' if report['protected_records']['equal_multiset'] else 'RESET08_PROTECTED_DIFFER_HOLD',flush=True)
    print('RESET08_PNG_EQUAL' if report['embedded_png_multiset_equal'] else 'RESET08_PNG_DIFFER_HOLD',flush=True)
    print('RESET08_PRIVATE_LINEAGE_VERIFIED_NOT_EXPORT_APPROVAL',flush=True)

def selftest():
    def vi(n):
        a=bytearray()
        while n>=128:a.append((n&127)|128);n>>=7
        return bytes(a)+bytes([n])
    def field(f,x):return vi(f*8+2)+vi(len(x))+x
    def row(f,name,extra=b''):return field(f,field(2,name.encode())+extra)
    def make(hair=b'a',other=b'b',bad=False):
        top=b''.join(field(f,b'x') for f in (1,2,3,6))
        top+=row(4,h.FRONT,field(3,hair))+row(4,h.BACK)
        top+=b''.join(row(4,'other'+str(i),field(3,other) if i==0 else b'') for i in range(50))
        top+=b''.join(row(5,'group'+str(i)) for i in range(40))
        return top+(row(4,'extra') if bad else b'')
    def pack(data):
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:
            for name in v.NAMES:z.writestr(name,data if name=='v1model/data.bin' else b'fixture')
        return b.getvalue()
    a=pack(make()); b=pack(make(hair=b'c'))
    assert compare(a,b)['protected_records']['equal_multiset']
    assert not compare(a,pack(make(other=b'd')))['protected_records']['equal_multiset']
    assert compare(a,b)==compare(a,b)
    assert len(protected(make()))==94
    try:protected(make(bad=True))
    except ValueError:pass
    else:raise AssertionError('bad layout accepted')
    print('RESET08_SYNTHETIC_5_PASS')

if __name__=='__main__':
    try:
        if sys.argv[1:]==['--selftest']:selftest();raise SystemExit(0)
        r.require(sys.argv[1:]==['compare'])
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'private-preservation'))
        from release_transport import request
        run(request,os.environ.copy())
    except SystemExit:raise
    except Exception:
        print('RESET08_BLOCKED_AT_'+r.STAGE,flush=True)
        raise SystemExit(1) from None
