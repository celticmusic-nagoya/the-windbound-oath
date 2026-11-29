"""W151: version-scoped read-only hair material reference audit, no native mutation."""
import collections,hashlib,io,struct,zipfile,json,os,sys
from pathlib import Path
import morwen_public_recovery_hair_records as h
import morwen_public_recovery as r
import morwen_public_recovery_successor as s
import morwen_public_recovery_verified_trial as v
import morwen_public_recovery_source_delta as d

def sha(x): return hashlib.sha256(x).hexdigest()
def require(ok):
    if not ok: raise ValueError('UNRECOGNIZED_MATERIAL_LAYOUT')
def unique(rows):
    out={}
    for key,val in rows:
        require(key not in out);out[key]=val
    return out

def inventory(h,raw):
    by,protected=h.index_top(h.parse(raw)); front=by[h.FRONT]; payload=h.one(front,3); mat=h.one(payload,2)
    refs=collections.Counter(h.material_ref(g) for g in h.group_records(front))
    back=collections.Counter()
    for g in h.group_records(by[h.BACK]):back[h.material_ref(g)]+=len(h.many(g,5))
    glob=unique((h.txt(h.one(x,1)),sha(x)) for x in h.many(h.one(h.one(raw,3),5),9))
    require(set(refs)|set(back)<=set(glob))
    comp=unique((h.txt(h.one(x,1)),h.txt(h.path(x,6,1))) for x in h.many(mat,6))
    layers=unique((h.txt(h.one(x,1)),h.txt(h.path(x,5,1,2))) for x in h.many(mat,5))
    png=unique((h.txt(h.one(x,1)),h.one(x,2)) for x in h.many(h.one(payload,6),1))
    out=[]
    for record in h.many(mat,1):
        slots=unique((h.txt(h.one(x,1)),h.txt(h.path(x,2,1))) for x in h.many(record,13))
        require(set(slots)=={'MainTexture','ShadeTexture','EmissionMapTexture'})
        entries={}
        for name,c in slots.items():
            layer=comp[c]; key=layers[layer]; data=png[key]
            require(len(data)>=33 and data[:16]==b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR')
            w,ht=struct.unpack_from('>II',data,16);require(0<w<=8192 and 0<ht<=8192)
            entries[name]=dict(composite=c,layer=layer,blob=key,png_sha256=sha(data),size=[w,ht])
        out.append(dict(id=h.txt(h.one(record,1)),sha256=sha(record),slots=entries))
    require(len(out)>0 and len({x['id'] for x in out})==len(out))
    fields=collections.Counter((f,t,sha(val) if isinstance(val,bytes) else str(val)) for f,t,val in h.parse(mat))
    return dict(material_block_sha256=sha(mat),fields=sorted([f,t,s,n] for (f,t,s),n in fields.items()),records=out,front_refs=dict(refs),back_strands_by_ref=dict(back),global_records=glob,protected=protected)

def compare(a,b):
    A={x['id']:x for x in a['records']};B={x['id']:x for x in b['records']}
    ca=collections.Counter((f,t,s) for f,t,s,n in a['fields'] for _ in range(n));cb=collections.Counter((f,t,s) for f,t,s,n in b['fields'] for _ in range(n))
    shared=set(A)&set(B)
    return dict(block_equal=a['material_block_sha256']==b['material_block_sha256'],global_equal=a['global_records']==b['global_records'],back_equal=a['back_strands_by_ref']==b['back_strands_by_ref'],protected_equal=sorted(a['protected'])==sorted(b['protected']),removed_fields=sorted([f,t,s,n] for (f,t,s),n in (ca-cb).items()),added_fields=sorted([f,t,s,n] for (f,t,s),n in (cb-ca).items()),added_record_ids=sorted(set(B)-set(A)),removed_record_ids=sorted(set(A)-set(B)),retained=[dict(id=k,record_equal=A[k]['sha256']==B[k]['sha256'],slots={n:dict(png_equal=A[k]['slots'][n]['png_sha256']==B[k]['slots'][n]['png_sha256'],link_equal=A[k]['slots'][n]==B[k]['slots'][n]) for n in sorted(A[k]['slots'])}) for k in sorted(shared)],front_ref_changes=a['front_refs']!=b['front_refs'],shared_back_by_front_ref={k:b['back_strands_by_ref'].get(k,0) for k in b['front_refs']})

def selftest():
    import copy
    m=dict(id='m',sha256='r',slots={x:dict(png_sha256='p',composite='c',layer='l',blob='b',size=[512,1024]) for x in ('MainTexture','ShadeTexture','EmissionMapTexture')})
    a=dict(material_block_sha256='a',fields=[[1,2,'f',2]],records=[m],front_refs={'g':1},back_strands_by_ref={'g':59},global_records={'g':'h'},protected=[[4,'x','p']])
    b=copy.deepcopy(a);delta=compare(a,b);assert delta['block_equal'] and delta['shared_back_by_front_ref']=={'g':59} and not delta['added_fields']
    b['fields'][0][-1]=1;delta=compare(a,b);assert delta['removed_fields']==[[1,2,'f',1]]
    b['records'][0]['slots']['MainTexture']['composite']='c2';delta=compare(a,b);assert delta['retained'][0]['slots']['MainTexture']=={'png_equal':True,'link_equal':False}
    b['records'][0]['slots']['MainTexture']['png_sha256']='p2';assert not compare(a,b)['retained'][0]['slots']['MainTexture']['png_equal']
    b['global_records']['g']='h2';assert not compare(a,b)['global_equal']
    b['back_strands_by_ref']['g']=58;assert not compare(a,b)['back_equal']
    b['front_refs']={'new':1};assert compare(a,b)['shared_back_by_front_ref']=={'new':0}
    b['protected'][0][2]='changed';assert not compare(a,b)['protected_equal']
    try:unique([('a',1),('a',2)])
    except ValueError:pass
    else:raise AssertionError('duplicate accepted')
    print('MATERIAL_DELTA_SYNTHETIC_9_PASS')

def data_bin(native):
    with zipfile.ZipFile(io.BytesIO(native)) as z:
        r.require(v.inventory(z,nested=True)==v.NAMES)
        meta=v.unique_json(z.read('meta.json'));model=v.unique_json(z.read('v1model/meta.json'))
        require([meta[k] for k in ('vroidVersionMajor','vroidVersionMinor','vroidVersionPatch')]==[2,16,0] and model['modelBinEncodingVersion']==1)
        return z.read('v1model/data.bin')

def run(api,env,root):
    r.stage('MATERIAL_FENCE');s.fence(api,env,root)
    pin=v.unique_json((root/'pin.json').read_bytes()); native=v.verify((root/'source.zip').read_bytes(),pin)
    r.require(pin['source_sha256']==r.NATIVE_SHA and native==(Path(env['RUNNER_TEMP'])/'Morwen-resume.vroid').read_bytes())
    r.stage('MATERIAL_PARENT');parent=d.fetch_parent(api,env)
    r.stage('MATERIAL_PARENT_LAYOUT');a=inventory(h,data_bin(parent))
    require(len(a['records'])==1 and sum(a['back_strands_by_ref'].values())==59)
    r.stage('MATERIAL_SUCCESSOR_LAYOUT');b=inventory(h,data_bin(native))
    r.stage('MATERIAL_COMPARE');delta=compare(a,b)
    png_a=collections.Counter((name,x['png_sha256']) for m in a['records'] for name,x in m['slots'].items())
    png_b=collections.Counter((name,x['png_sha256']) for m in b['records'] for name,x in m['slots'].items())
    delta['slot_png_multiset_equal']=png_a==png_b
    delta['shared_back_present']=any(delta['shared_back_by_front_ref'].values())
    # Stored slot names and fingerprint links are evidence, not official schema, UI correspondence, or visual approval.
    data=json.dumps(dict(status='MATERIAL_RECORDS_READ_ONLY_NOT_ADOPTED',parent_sha256=sha(parent),successor_sha256=sha(native),parent=a,successor=b,delta=delta,run_id=env['GITHUB_RUN_ID'],limitations=['No native edit, writer transfer or material import.','Image SHA compares exact PNG bytes, not pixel-equivalent colors or UI layer names.','Material layout interpretation is specific to these sources; no claim of exhaustive dependencies or verified MToon appearance.']),sort_keys=True,indent=2,allow_nan=False).encode()
    members={'material-records.json':data,'SHA256SUMS.json':json.dumps({'material-records.json':sha(data)}).encode()}
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as z:
        for name,val in members.items():
            info=zipfile.ZipInfo(name);info.external_attr=0o100600<<16;z.writestr(info,val)
    result=buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(result)) as z:
        r.verify_inventory(z);r.require(all(z.read(k)==x for k,x in members.items()))
    r.stage('MATERIAL_POST_FENCE');s.fence(api,env,root);r.publish_private(api,env,result,'recovery')
    print('MATERIAL_RECORDS_PRIVATE_VERIFIED_NOT_ADOPTED',flush=True)
    print('MATERIAL_SLOT_PNG_MULTISET_EQUAL' if delta['slot_png_multiset_equal'] else 'MATERIAL_SLOT_PNG_MULTISET_DIFFER_HOLD',flush=True)
    print('MATERIAL_GLOBAL_AND_BACK_EQUAL' if delta['global_equal'] and delta['back_equal'] and delta['protected_equal'] else 'MATERIAL_PROTECTED_DIFFER_HOLD',flush=True)
    print('MATERIAL_FRONT_SHARED_BACK_PRESENT_HOLD' if delta['shared_back_present'] else 'MATERIAL_FRONT_BACK_REF_DISJOINT_NOT_IMPORT_APPROVAL',flush=True)

if __name__=='__main__':
    try:
        if sys.argv[1:]==['--selftest']:selftest()
        else:
            r.require(not sys.argv[1:])
            sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'private-preservation'))
            from release_transport import request
            env=os.environ.copy();root=Path(env['RUNNER_TEMP'])/'morwen-private-recovery'
            r.require(root.is_dir() and not root.is_symlink() and root.stat().st_mode&0o077==0)
            run(request,env,root)
    except Exception:
        print('MATERIAL_BLOCKED_AT_'+r.STAGE,flush=True)
        raise SystemExit(1) from None
