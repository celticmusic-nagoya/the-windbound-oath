"""Review candidate. Invoke only from separately reviewed trusted-main Q10 jobs."""
import json, os, sys
from pathlib import Path
from checkpoint_contract import need, sha, unique_json, restore, LIMIT, native_check
from private_checkpoint_transport import admit, private, publish, receive, checkpoint_pins

def read(p, cap):
    need(p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=cap,'regular input')
    data=p.read_bytes();need(0<len(data)<=cap,'input cap');return data

def source(root, home):
    ev=root/'evidence'
    need(read(ev/'clean-start-status.txt',256).strip()==b'FRESH_STANDARD_NATIVE_SAVED_REOPENED_REVIEW_REQUIRED','fresh source')
    need(read(ev/'body-stage.txt',256).strip()==b'BODY_FIRST_MORPH_SAVED_REOPENED','edit stage')
    m=unique_json(read(ev/'body-morph.json',16384))
    need(m['control']=='Head Size' and m['status']=='FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED','edit scope')
    base=read(ev/'model.vroid',LIMIT);raw=read(ev/'body-candidate.vroid',LIMIT)
    need(base==read(ev/'standard-before-body.vroid',LIMIT) and raw!=base and raw==read(home/'Documents/model.vroid',LIMIT),'source binding')
    # Validate both ZIP inventories and expansion bounds before CRC or member reads.
    native_check(base);native_check(raw)
    import io,zipfile
    with zipfile.ZipFile(io.BytesIO(base)) as a,zipfile.ZipFile(io.BytesIO(raw)) as b:
        need(set(a.namelist())==set(b.namelist()) and a.read('v1model/data.bin')!=b.read('v1model/data.bin'),'native delta')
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
    event=unique_json(read(Path(os.environ['GITHUB_EVENT_PATH']),4*1024*1024))
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'private-preservation'))
    from release_transport import request, TransportError
    worker(sys.argv[1],root,Path.home(),os.environ,event,request,TransportError)
if __name__=='__main__':
    try:main()
    except Exception:
        print('Q10_WORKER_BLOCKED',file=sys.stderr);sys.exit(1)
