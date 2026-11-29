"""W148: exact successor native record measurements, read-only, private evidence only.
Version-scoped wire paths from W112/W119; no official schema, world geometry or edit authority.
"""
import collections, io, json, math, os, struct, sys, zipfile
from pathlib import Path
import morwen_public_recovery as r
import morwen_public_recovery_successor as s
import morwen_public_recovery_verified_trial as v
import morwen_public_recovery_source_delta as d

FRONT = 'TransferableType.N00.HairFront'
BACK = 'TransferableType.N00.HairBack'
FRONT_GROUP = 'TransferableGroupType.N00.Level1.HairFront'
def req(ok):
    if not ok: raise ValueError('UNRECOGNIZED_RECORD_LAYOUT')

def parse(raw):
    pos=0; out=[]
    while pos<len(raw):
        tag,pos=d.varint(raw,pos); f,t=tag>>3,tag&7
        req(0<f<1<<29)
        start=pos
        if t==0:
            value,pos=d.varint(raw,pos)
        elif t in (1,5):
            pos+=8 if t==1 else 4; value=raw[start:pos]
        elif t==2:
            n,pos=d.varint(raw,pos); start=pos; pos+=n; value=raw[start:pos]
        else: raise ValueError('UNSUPPORTED_WIRE_TYPE')
        req(pos<=len(raw) and len(out)<100000)
        out.append((f,t,value))
    return out

def many(raw,f,t=2):
    return [x[2] for x in parse(raw) if x[0]==f and x[1]==t]
def one(raw,f,t=2):
    vals=many(raw,f,t); req(len(vals)==1); return vals[0]
def path(raw,*fields):
    for f in fields: raw=one(raw,f)
    return raw
def txt(raw): return raw.decode('utf-8')
def fl(raw,f):
    x=struct.unpack('<f',one(raw,f,5))[0]; req(math.isfinite(x)); return x

def group_records(raw):
    x=path(raw,3,4,2)
    return [one(z,1) for z in many(x,4)]
def material_ref(g): return txt(path(g,4,5,2))

def guide_tree(raw,depth=0):
    # Preserve numeric wire paths without asserting scale, axes, geometry or UI semantics.
    req(depth<8)
    out=[]
    for f,t,val in parse(raw):
        if t==5:
            x=struct.unpack('<f',val)[0]; req(math.isfinite(x)); out.append([f,t,x])
        elif t==2: out.append([f,t,guide_tree(val,depth+1)])
        elif t==0: out.append([f,t,val])
        else: raise ValueError('UNEXPECTED_GUIDE_WIRE_TYPE')
    return out

def index_top(top):
    req(collections.Counter(f for f,t,x in top)=={1:1,2:1,3:1,4:52,5:40,6:1})
    by_name={}; protected=[]; target_group=0
    for f,t,x in top:
        req(t==2)
        name=txt(one(x,2)) if f in (4,5) else 'top_'+str(f)
        # W108 has seven same-name AdditionalClothingSkinAlphaMask records.
        # Only target hair categories must be unique; keep EVERY other fingerprint.
        if f==4 and name in (FRONT,BACK):
            req(name not in by_name); by_name[name]=x
        if (f,name)==(5,FRONT_GROUP): target_group+=1
        if (f,name) not in ((4,FRONT),(5,FRONT_GROUP)):
            protected.append([f,name,r.sha(x)])
    req(set(by_name)=={FRONT,BACK} and target_group==1)
    return by_name,protected

def inspect(native):
    with zipfile.ZipFile(io.BytesIO(native)) as z:
        r.require(v.inventory(z,nested=True)==v.NAMES)
        meta=v.unique_json(z.read('meta.json')); model=v.unique_json(z.read('v1model/meta.json'))
        req([meta[k] for k in ('vroidVersionMajor','vroidVersionMinor','vroidVersionPatch')]==[2,16,0] and model['modelBinEncodingVersion']==1)
        raw=z.read('v1model/data.bin')
    by_name,protected=index_top(parse(raw))
    front=by_name[FRONT]; back=group_records(by_name[BACK]); groups=[]
    global_record=one(raw,3); mats={}
    for x in many(one(global_record,5),9):
        key=txt(one(x,1)); req(key not in mats); mats[key]=r.sha(x)
    for g in group_records(front):
        mid=material_ref(g); req(mid in mats)
        strands=[]
        for h in many(g,5):
            z=path(h,3,1); dims=path(z,3,3)
            pts=[[fl(one(k,1),i) for i in (1,2,3)] for k in many(z,4)]
            req(1<=len(pts)<=10000)
            strands.append(dict(label=txt(path(z,7,4)),sha256=r.sha(h),width_parameter=fl(one(dims,3),1),thickness_parameter=fl(one(dims,4),1),stored_vector_1=pts))
        guide=one(g,6); shared=[x for x in back if material_ref(x)==mid]
        groups.append(dict(id=txt(one(g,1)),sha256=r.sha(g),guide_sha256=r.sha(guide),guide_numeric_wire_tree=guide_tree(guide),material_ref=mid,global_material_sha256=mats[mid],shared_back_groups=len(shared),shared_back_strands=sum(len(many(x,5)) for x in shared),strands=strands))
    req(len({x['id'] for x in groups})==len(groups) and 1<=len(groups)<=16)
    return dict(native_sha256=r.sha(native),front_material_block_sha256=r.sha(path(front,3,2)),protected=protected,groups=groups,back_groups=len(back))

def compare(a,b):
    old={x['id']:x for x in a['groups']}; new={x['id']:x for x in b['groups']}
    return dict(protected_equal=sorted(a['protected'])==sorted(b['protected']),front_material_equal=a['front_material_block_sha256']==b['front_material_block_sha256'],
        retained=[dict(id=k,group_equal=old[k]['sha256']==new[k]['sha256'],guide_equal=old[k]['guide_sha256']==new[k]['guide_sha256'],material_equal=old[k]['material_ref']==new[k]['material_ref'],strands_equal=[x['sha256'] for x in old[k]['strands']]==[x['sha256'] for x in new[k]['strands']]) for k in sorted(old.keys()&new.keys())],
        added_group_ids=sorted(new.keys()-old.keys()),removed_group_ids=sorted(old.keys()-new.keys()))

def run(api,env,root):
    r.stage('HAIR_RECORD_FENCE'); s.fence(api,env,root)
    pin=v.unique_json((root/'pin.json').read_bytes()); native=v.verify((root/'source.zip').read_bytes(),pin)
    r.require(pin['source_sha256']==r.NATIVE_SHA and native==(Path(env['RUNNER_TEMP'])/'Morwen-resume.vroid').read_bytes())
    r.stage('HAIR_RECORD_PARENT'); parent=d.fetch_parent(api,env)
    r.stage('HAIR_RECORD_PARENT_LAYOUT'); a=inspect(parent)
    r.stage('HAIR_RECORD_SUCCESSOR_LAYOUT'); b=inspect(native)
    r.stage('HAIR_RECORD_COMPARE'); delta=compare(a,b)
    r.require(len(a['groups'])==1 and len(a['groups'][0]['strands'])==5 and a['back_groups']==18)
    report=dict(status='EXACT_NATIVE_RECORDS_NOT_WORLD_GEOMETRY_NOT_D4',parent=a,successor=b,delta=delta,run_id=env['GITHUB_RUN_ID'],source_release_asset_id=pin['asset_id'],limitations=['Wire field paths inferred from qualified VRoid 2.16.0 samples, not official schema','Guide and strand numbers are stored records only; no physical units, transform evaluation, scalp surface or attachment claimed','No native writer, GUI edit, VRM export or material import; no adoption'])
    data=json.dumps(report,sort_keys=True,indent=2,allow_nan=False).encode()
    members={'hair-records.json':data,'SHA256SUMS.json':json.dumps({'hair-records.json':r.sha(data)}).encode()}
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as z:
        for name,data in members.items():
            info=zipfile.ZipInfo(name); info.external_attr=0o100600<<16; z.writestr(info,data)
    raw=buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        r.verify_inventory(z); r.require(all(z.read(k)==x for k,x in members.items()))
    r.stage('HAIR_RECORD_POST_FENCE'); s.fence(api,env,root); r.publish_private(api,env,raw,'recovery')
    print('HAIR_NATIVE_RECORDS_PRIVATE_VERIFIED_NOT_D4',flush=True)
    print('HAIR_PROTECTED_RECORDS_EQUAL' if delta['protected_equal'] else 'HAIR_PROTECTED_RECORDS_DIFFER_HOLD',flush=True)
    print('HAIR_FRONT_MATERIAL_EQUAL' if delta['front_material_equal'] else 'HAIR_FRONT_MATERIAL_DIFFER_HOLD',flush=True)

def selftest():
    # Exact wire parser positive and malformed controls (no production bytes).
    assert parse(b'\x08\x07\x12\x02ab')==[(1,0,7),(2,2,b'ab')]
    assert guide_tree(b'\x0a\x05\x0d'+struct.pack('<f',.5))==[[1,2,[[1,5,.5]]]]
    for bad in (b'\x12\x03a',b'\x00',b'\x0d\x00',b'\x0b'):
        try:parse(bad)
        except ValueError:pass
        else:raise AssertionError('malformed accepted')
    try:guide_tree(b'\x0d'+struct.pack('<f',float('nan')))
    except ValueError:pass
    else:raise AssertionError('nonfinite accepted')
    assert one(b'\x12\x01a',2)==b'a'
    print('HAIR_RECORD_SYNTHETIC_8_PASS',flush=True)
    def vi(n):
        out=bytearray()
        while n>=128: out.append((n&127)|128); n>>=7
        out.append(n); return bytes(out)
    def named(name): 
        data=name.encode(); return b'\x12'+vi(len(data))+data
    top=[(f,2,b'') for f in (1,2,3,6)]
    names=[FRONT,BACK]+['other-'+str(i) for i in range(43)]+['duplicate-mask']*7
    top += [(4,2,named(n)) for n in names]
    top += [(5,2,named(n)) for n in [FRONT_GROUP]+['group-'+str(i) for i in range(39)]]
    _, protected=index_top(top)
    assert len(protected)==94 and sum(x[1]=='duplicate-mask' for x in protected)==7
    for replacement in (FRONT,BACK):
        bad=list(top); bad[6]=(4,2,named(replacement))
        try:index_top(bad)
        except ValueError:pass
        else:raise AssertionError('duplicate target accepted')
    bad=list(top); bad[-1]=(5,2,named(FRONT_GROUP))
    try:index_top(bad)
    except ValueError:pass
    else:raise AssertionError('duplicate target group accepted')
    bad=list(top); bad[6]=(4,2,named('other-changed'))
    assert sorted(index_top(bad)[1])!=sorted(protected)
    print('HAIR_RECORD_DUPLICATE_CATEGORY_5_PASS',flush=True)


if __name__=='__main__':
    try:
        if sys.argv[1:]==['--selftest']: selftest()
        else:
            r.require(not sys.argv[1:])
            sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'private-preservation'))
            from release_transport import request
            env=os.environ.copy(); root=Path(env['RUNNER_TEMP'])/'morwen-private-recovery'
            r.require(root.is_dir() and not root.is_symlink() and root.stat().st_mode&0o077==0)
            run(request,env,root)
    except Exception:
        print('HAIR_RECORD_BLOCKED_AT_'+r.STAGE,flush=True)
        raise SystemExit(1) from None
