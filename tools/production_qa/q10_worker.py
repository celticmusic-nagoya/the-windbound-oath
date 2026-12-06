"""Review candidate. Invoke only from separately reviewed trusted-main Q10 jobs."""
import hashlib, io, json, os, runpy, sys, zipfile
from pathlib import Path
from checkpoint_contract import need, sha, unique_json, restore, LIMIT, native_check, zip_inventory, edit_check
from private_checkpoint_transport import admit, private, publish, receive, checkpoint_pins

def read(p, cap):
    need(p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=cap,'regular input')
    with p.open('rb') as f: data=f.read(cap+1)
    need(0<len(data)<=cap,'input cap');return data


# Only Q10's private scratch copies are altered. Existing main helpers stay intact.
START='morwen_public_recovery_clean_start.sh'
BODY='morwen_public_recovery_clean_body.sh'
PACK='morwen_public_recovery_clean_package.py'
PINS={START:'e3d90daf991b31f34060f3478888a5b04762379e',BODY:'b956a0e4e86629c0bc1aae4d8180c0e69814d01e',PACK:'eb9a063442717d52b73139442e96d79f7da2752e'}
LOCAL_CAP=64*1024*1024
def pinned_source(p,digest):
    raw=read(p,128*1024)
    need(hashlib.sha1(('blob %d\0'%len(raw)).encode()+raw).hexdigest()==digest,'helper pin')
    return raw.decode('utf-8')
def once(s,old,new):
    need(s.count(old)==1,'unique helper patch anchor')
    return s.replace(old,new,1)
def native_delta(base,raw):
    native_check(base);native_check(raw)
    need(raw!=base,'native delta')
    with zipfile.ZipFile(io.BytesIO(base)) as a,zipfile.ZipFile(io.BytesIO(raw)) as b:
        need(set(a.namelist())==set(b.namelist()) and a.read('v1model/data.bin')!=b.read('v1model/data.bin'),'native delta')
def snapshot_native(doc,ev):
    raw=read(doc,LIMIT);native_check(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members={n:sha(z.read(n)) for n in z.namelist()}
    out=ev/'model.vroid'
    with out.open('xb') as f:f.write(raw)
    need(read(out,LIMIT)==raw and read(doc,LIMIT)==raw,'snapshot readback')
    with (ev/'new-native.json').open('x') as f:
        json.dump(dict(sha256=sha(raw),members=members,status='FRESH_SAVE_REOPEN_PENDING'),f,indent=2)
def snapshot_edit(doc,ev):
    base=read(ev/'standard-before-body.vroid',LIMIT);raw=read(doc,LIMIT)
    native_delta(base,raw)
    out=ev/'body-candidate.vroid'
    with out.open('xb') as f:f.write(raw)
    need(read(out,LIMIT)==raw and read(doc,LIMIT)==raw,'edited snapshot readback')
def checked_local_archive(raw,exact=None):
    need(0<len(raw)<=LOCAL_CAP,'local archive size')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=zip_inventory(z,LOCAL_CAP,25,exact=exact,stored=True)
        need(len(names)==25,'local archive inventory')
        need(z.testzip() is None,'local archive CRC')
def reopened_native(doc,expected):
    raw=read(doc,LIMIT);native_check(raw)
    need(sha(raw)==expected,'reopened native digest')
def prepare_helpers(root,source_dir):
    need(root.is_dir() and not root.is_symlink() and root.stat().st_mode&0o077==0,'private workspace')
    s,b,p=[pinned_source(source_dir/n,PINS[n]) for n in (START,BODY,PACK)]
    # Exclude the historical resume branch entirely, not merely an environment toggle.
    begin='if test "${MORWEN_RESUME_STANDARD:-}" = 1; then\n'
    finish='fi\nhome_click clean-home-ready New\n'
    need(s.count(begin)==1 and s.count(finish)==1,'fresh-only anchors')
    i=s.index(begin);j=s.index(finish,i)
    s=s[:i]+s[j+3:]
    old="""import hashlib,json,pathlib,shutil,sys,zipfile
p=pathlib.Path(sys.argv[1]); out=pathlib.Path('evidence/model.vroid')
with zipfile.ZipFile(p) as z:
    assert z.testzip() is None
    assert len(z.namelist())==len(set(z.namelist()))
    assert 'v1model/data.bin' in z.namelist() and z.getinfo('v1model/data.bin').file_size>0
    members={n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
with p.open('rb') as src,out.open('xb') as dst: shutil.copyfileobj(src,dst)
assert out.read_bytes()==p.read_bytes()
pathlib.Path('evidence/new-native.json').write_text(json.dumps({'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'members':members,'status':'FRESH_SAVE_REOPEN_PENDING'},indent=2)+'\\n')"""
    s=once(s,old,"""from pathlib import Path
from q10_worker import snapshot_native
import sys
snapshot_native(Path(sys.argv[1]),Path('evidence'))""")
    old="""import hashlib,sys,zipfile,pathlib
p=pathlib.Path(sys.argv[1]); a=pathlib.Path('evidence/standard-before-body.vroid')
assert p.is_file() and not p.is_symlink() and p.read_bytes()!=a.read_bytes()
with zipfile.ZipFile(a) as x,zipfile.ZipFile(p) as y:
    assert x.testzip() is None and y.testzip() is None
    assert set(x.namelist())==set(y.namelist())
    assert x.read('v1model/data.bin')!=y.read('v1model/data.bin')
with pathlib.Path('evidence/body-candidate.vroid').open('xb') as o: o.write(p.read_bytes())"""
    b=once(b,old,"""from pathlib import Path
from q10_worker import snapshot_edit
import sys
snapshot_edit(Path(sys.argv[1]),Path('evidence'))""")
    b=once(b,'nav="$(dirname "${BASH_SOURCE[0]}")/morwen_public_recovery_clean_panel_nav.py"',
           'nav="$GITHUB_WORKSPACE/tools/production_qa/morwen_public_recovery_clean_panel_nav.py"')
    need('ZipFile(' not in s+b and 'testzip(' not in s+b and 'restored-standard.bin' not in s,'remaining raw ZIP or legacy route')
    # Retain the existing exact four-member/version/PNG/anchor requirements and tighter 64 MiB cap.
    p=once(p,'from pathlib import Path\n','from pathlib import Path\nfrom checkpoint_contract import zip_inventory\n')
    p=once(p,'        info = z.infolist()\n','        zip_inventory(z,CAP,4,exact=NAMES)\n        info = z.infolist()\n')
    p=once(p,"    with zipfile.ZipFile(io.BytesIO(data)) as z:\n        need(len(data) <= CAP and z.testzip() is None",
             "    need(0<len(data)<=CAP,'package bounds')\n    with zipfile.ZipFile(io.BytesIO(data)) as z:\n        zip_inventory(z,CAP,25,exact=set(out),stored=True)\n        need(z.testzip() is None")
    derived=root/'q10-derived';derived.mkdir(mode=0o700)
    for name,content in ((START,s),(BODY,b),('q10_clean_package.py',p)):
        with (derived/name).open('x',encoding='utf-8') as f:f.write(content)
    return derived
def fresh_package(root,doc,run,revision):
    # The pinned/derived pack performs the complete existing structural evidence QA.
    pack=runpy.run_path(str(root/'q10-derived/q10_clean_package.py'))['pack']
    raw=pack(root,doc,run,revision)
    checked_local_archive(raw)
    need(raw==pack(root,doc,run,revision),'non-deterministic package')
    return raw

def source(root, home):
    ev=root/'evidence'
    need(read(ev/'clean-start-status.txt',256).strip()==b'FRESH_STANDARD_NATIVE_SAVED_REOPENED_REVIEW_REQUIRED','fresh source')
    need(read(ev/'body-stage.txt',256).strip()==b'BODY_FIRST_MORPH_SAVED_REOPENED','edit stage')
    m=unique_json(read(ev/'body-morph.json',16384))
    need(m['control']=='Head Size' and m['status']=='FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED','edit scope')
    base=read(ev/'model.vroid',LIMIT);raw=read(ev/'body-candidate.vroid',LIMIT)
    need(base==read(ev/'standard-before-body.vroid',LIMIT) and raw!=base and raw==read(home/'Documents/model.vroid',LIMIT),'source binding')
    native_delta(base,raw)
    return raw,m

def worker(mode,root,home,env,event,api,error):
    token=env.get('DEST_TOKEN','');run,rev=admit(env,event,token)
    need(root.is_dir() and not root.is_symlink() and root.stat().st_mode&0o077==0,'private workspace')
    if mode=='preflight':
        private(api,token);return
    if mode=='produce':
        raw,m=source(root,home)
        out=Path(env['GITHUB_OUTPUT']);need(out.is_file() and not out.is_symlink(),'output file')
        pins=publish(api,token,env,event,raw,m['before'],m['after'],m['reopened'],error)
        need(source(root,home)[0]==raw,'producer source unchanged')
        with out.open('a') as f:
            for k,v in pins.items():f.write(f'{k}={v}\n')
        print('Q10_PRODUCER_READBACK_PASS',flush=True);return
    need(mode=='consume','mode')
    pins=dict(run=env['Q10_RUN'],revision=env['Q10_REVISION'],archive_sha=env['Q10_ARCHIVE_SHA'],native_sha=env['Q10_NATIVE_SHA'],size=int(env['Q10_SIZE']),release_id=int(env['Q10_RELEASE_ID']),asset_id=int(env['Q10_ASSET_ID']))
    target=home/'Documents/model.vroid';need(not os.path.lexists(target),'existing target')
    receipt=root/'q10-receipt.json';need(not os.path.lexists(receipt),'existing receipt')
    blob=receive(api,token,env,event,pins)
    r=restore(blob,target,**checkpoint_pins(pins))
    r.update(release_id=pins['release_id'],asset_id=pins['asset_id'],archive_sha256=pins['archive_sha'])
    with receipt.open('x') as f:json.dump(r,f,sort_keys=True)
    need(sha(read(target,LIMIT))==pins['native_sha'],'restore SHA')
    print('Q10_CONSUMER_RESTORE_PASS',flush=True)

def main():
    os.umask(0o077)
    need(len(sys.argv)==2,'mode')
    root=Path(os.environ['RUNNER_TEMP'])/'morwen-clean-qualification'
    if sys.argv[1]=='prepare':
        need(not any(os.environ.get(k) for k in ('DEST_TOKEN','GH_TOKEN','GITHUB_TOKEN')),'credential-free prepare')
        prepare_helpers(root,Path(os.environ['GITHUB_WORKSPACE'])/'tools/production_qa')
        print('Q10_DERIVED_HELPERS_PREPARED',flush=True)
        return
    event=unique_json(read(Path(os.environ['GITHUB_EVENT_PATH']),4*1024*1024))
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'private-preservation'))
    from release_transport import request, TransportError
    worker(sys.argv[1],root,Path.home(),os.environ,event,request,TransportError)
if __name__=='__main__':
    try:main()
    except Exception:
        print('Q10_WORKER_BLOCKED',file=sys.stderr);sys.exit(1)
