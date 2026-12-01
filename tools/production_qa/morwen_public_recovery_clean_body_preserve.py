"""Detached clean body package. Existing private Release transport only.

No production lease, canonical pointer, prior native input, public artifact or
privilege change. The existing protected environment must authorize the job.
"""
import hashlib,io,json,os,re,sys,zipfile
from pathlib import Path
import morwen_public_recovery_clean_package as native
from transfer_private_release import publish_package

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'private-preservation'))
from release_transport import request

REPO='celticmusic-nagoya/the-windbound-oath'
DEST=REPO+'-handoff'
BASE='https://api.github.com/repos/'+DEST
ACTIVATION='[MORWEN-CLEAN-BODY-C20]'
def need(ok):
    if not ok: raise ValueError('blocked')

def gate():
    e=os.environ
    need(e.get('GITHUB_REPOSITORY')==REPO and e.get('GITHUB_EVENT_NAME')=='push'
         and e.get('GITHUB_REF')=='refs/heads/main' and e.get('GITHUB_ACTOR_ID')=='315379131'
         and e.get('GITHUB_RUN_ATTEMPT')=='1' and e.get('MORWEN_PRIVATE_TRANSFER_APPROVED')=='true'
         and bool(e.get('DEST_TOKEN')) and e.get('RUNNER_ENVIRONMENT')=='github-hosted')
    event=json.loads(Path(e['GITHUB_EVENT_PATH']).read_text())
    # Same trusted main-push admission path previously used by protected recovery.
    # Never accept PR code, force-push, branch creation/deletion or stale revision.
    rev=e.get('CANDIDATE_REVISION','')
    before=event.get('before','')
    need(event['repository']['private'] is False
         and event['repository']['full_name']==REPO
         and event.get('ref')=='refs/heads/main'
         and event.get('deleted') is False and event.get('created') is False
         and event.get('forced') is False
         and re.fullmatch('[0-9a-f]{40}',rev) and rev!='0'*40
         and re.fullmatch('[0-9a-f]{40}',before) and before!='0'*40 and before!=rev
         and event.get('after')==rev==e.get('GITHUB_SHA')
         and event['head_commit']['id']==rev
         and event['head_commit']['message'].startswith(ACTIVATION)
         and re.fullmatch('[1-9][0-9]{0,19}',e['GITHUB_RUN_ID']))
    repo=request(e['DEST_TOKEN'],'GET',BASE)
    need(repo.get('full_name')==DEST and repo.get('private') is True and repo.get('id')==1420925740)
    return e

def pack(root):
    ev=root/'evidence'
    need(root.is_dir() and not root.is_symlink() and root.stat().st_mode&0o077==0)
    need((ev/'body-stage.txt').read_text().strip()=='BODY_FIRST_MORPH_SAVED_REOPENED')
    a=native.read_regular(ev/'standard-before-body.vroid',native.MODEL_CAP)
    b=native.read_regular(ev/'body-candidate.vroid',native.MODEL_CAP)
    need(a==native.read_regular(ev/'model.vroid',native.MODEL_CAP) and a!=b)
    need(b==native.read_regular(Path.home()/'Documents/model.vroid',native.MODEL_CAP))
    ma,mb=native.native_members(a),native.native_members(b)
    need(ma['v1model/data.bin']!=mb['v1model/data.bin'])
    morph=native.unique_json(native.read_regular(ev/'body-morph.json',16384))
    need(morph['status']=='FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED' and morph['control']=='Head Size'
         and morph['after']>morph['before'] and abs(morph['reopened']-morph['after'])<=.001)
    out={'Morwen-clean-body-first-morph.vroid':b,'fresh-standard-before-morph.vroid':a}
    for n in ('body-before','body-head-after','body-saved','body-reopened','body-reopened-panel',
              'body-view-front','body-view-left','body-view-right','body-view-back'):
        raw=native.read_regular(ev/(n+'.png'),native.PNG_CAP);native.png_evidence(raw)
        out[n+'.png']=raw
    out['receipt.json']=json.dumps(dict(status='FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED',
        candidate_sha256=native.sha(b),fresh_standard_sha256=native.sha(a),native_members=mb,
        source_native=None,source_design='Official Layer0; 6.25 heads target; no calibrated fit yet',
        morph=morph,run_id=os.environ['GITHUB_RUN_ID'],revision=os.environ['CANDIDATE_REVISION'],
        formal_adoption=False,independent_art_qa='NOT_RUN',head_ratio='NOT_MEASURED',
        limitations=['One bounded native Head Size sensitivity edit, not a finished Layer0 body.',
                     'Other body and face controls, hair, apparel and D4 remain pending.',
                     'Views are editor captures, not calibrated orthographic renders.']),sort_keys=True).encode()
    out['SHA256SUMS.json']=json.dumps({n:native.sha(x) for n,x in out.items()},sort_keys=True).encode()
    need(sum(map(len,out.values()))<=native.CAP-65536)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as z:
        for n in sorted(out):
            i=zipfile.ZipInfo(n);i.external_attr=0o100600<<16;z.writestr(i,out[n])
    raw=buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(z.testzip() is None and set(z.namelist())==set(out) and all(z.read(n)==v for n,v in out.items()))
    return raw

def main():
    e=gate()
    if sys.argv[1:] == ['preflight']:
        print('CLEAN_BODY_PRIVATE_DESTINATION_AUTHORIZED');return
    need(sys.argv[1:]==['preserve'])
    root=Path(e['RUNNER_TEMP'])/'morwen-clean-qualification'
    raw=pack(root)
    need(raw==pack(root))
    # Same existing create-only draft/upload/readback/final-readback transport.
    result=publish_package(raw,e['DEST_TOKEN'],e['GITHUB_RUN_ID'],e['CANDIDATE_REVISION'],'7307351529',request,kind='clean-body-native')
    need(result['scope']=='PRIVATE_CANDIDATE_READBACK_VERIFIED')
    print('CLEAN_BODY_PRIVATE_READBACK_VERIFIED')

if __name__=='__main__':
    try:main()
    except Exception:
        print('CLEAN_BODY_PRIVATE_PRESERVATION_BLOCKED')
        raise SystemExit(1) from None
