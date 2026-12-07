"""Q10 candidate only. Existing private release REST transport, no PR credentials.
No executable entry point: trusted reviewed workflow must supply the existing API.
"""
import json, re
from checkpoint_contract import identity, need, package, verify, sha, LIMIT
REPO='celticmusic-nagoya/the-windbound-oath'
DEST=REPO+'-handoff'; BASE='https://api.github.com/repos/'+DEST
ACTIVATION='[TWO-Q10-DISPOSABLE-PRESERVATION]'
# One normal main transition only; stale or later main revisions fail closed.
ACTIVATION_BEFORE='057dd28d8ab4d9468fcc984cfffe943e74990d1b'
NAME='Q10-disposable-checkpoint.zip'

def admit(e,event,token):
    run,rev=e.get('GITHUB_RUN_ID'),e.get('GITHUB_SHA'); identity(run,rev)
    need(bool(token) and e.get('GITHUB_REPOSITORY')==REPO and e.get('GITHUB_EVENT_NAME')=='push' and e.get('GITHUB_REF')=='refs/heads/main' and e.get('GITHUB_ACTOR_ID')=='315379131' and e.get('GITHUB_RUN_ATTEMPT')=='1' and e.get('RUNNER_ENVIRONMENT')=='github-hosted' and e.get('RUNNER_OS')=='macOS' and e.get('MORWEN_PRIVATE_TRANSFER_APPROVED')=='true','trusted main admission')
    repo=event.get('repository',{}); h=event.get('head_commit') or {}
    need(repo.get('id')==1408120919 and repo.get('full_name')==REPO and repo.get('private') is False and event.get('ref')=='refs/heads/main' and all(event.get(k) is False for k in ('created','deleted','forced')) and event.get('after')==rev==h.get('id') and h.get('message')==ACTIVATION,'event binding')
    before=event.get('before',''); identity(run,before);need(before==ACTIVATION_BEFORE and before!=rev,'single authorized main transition')
    return run,rev

def private(api,token):
    r=api(token,'GET',BASE)
    need(r.get('id')==1420925740 and r.get('full_name')==DEST and r.get('private') is True,'private destination')

def tag_for(run): return 'q10-disposable-runtime-run-'+run

def check_asset(a,size,digest):
    need(type(a.get('id')) is int and a['id']>0 and a.get('name')==NAME and a.get('state')=='uploaded' and a.get('size')==size and a.get('digest')=='sha256:'+digest,'asset binding')

def check_release(r,tag,draft):
    need(type(r.get('id')) is int and r['id']>0 and r.get('tag_name')==tag and r.get('draft') is draft and r.get('prerelease') is True,'release binding')

def checkpoint_pins(pins):
    return {k:pins[k] for k in ('run','revision','archive_sha','native_sha','size')}

def release_ids(pins):
    need(set(pins)=={'run','revision','archive_sha','native_sha','size','release_id','asset_id'},'transfer pin keys')
    need(all(type(pins[k]) is int and 0<pins[k]<2**63 for k in ('release_id','asset_id')),'transfer ID pins')

def bound_asset(api,token,pins,tag):
    release_ids(pins)
    r=api(token,'GET',BASE+'/releases/tags/'+tag);check_release(r,tag,False)
    need(r['id']==pins['release_id'],'release ID mismatch')
    assets=r.get('assets');need(isinstance(assets,list) and len(assets)==1,'asset inventory');a=assets[0];check_asset(a,pins['size'],pins['archive_sha'])
    need(a['id']==pins['asset_id'],'asset ID mismatch')
    return BASE+'/releases/assets/'+str(a['id'])

def publish(api,token,env,event,raw,before,after,reopened,missing_error):
    run,rev=admit(env,event,token); blob=package(raw,run,rev,before,after,reopened)
    pins=dict(run=run,revision=rev,archive_sha=sha(blob),native_sha=sha(raw),size=len(blob))
    verify(blob,**pins); tag=tag_for(run); private(api,token)
    ref=api(token,'GET',BASE+'/git/ref/heads/main'); obj=ref.get('object',{})
    target=obj.get('sha',''); identity(run,target); need(ref.get('ref')=='refs/heads/main' and obj.get('type')=='commit','destination target')
    for page in range(1,21):
        rows=api(token,'GET',BASE+f'/releases?per_page=100&page={page}')
        need(isinstance(rows,list) and len(rows)<=100 and all(x.get('tag_name')!=tag for x in rows),'release collision')
        if len(rows)<100: break
    else: raise ValueError('release inventory incomplete')
    for endpoint in ('/releases/tags/'+tag,'/git/ref/tags/'+tag):
        try: api(token,'GET',BASE+endpoint)
        except missing_error as ex: need(ex.status==404,'not proven absent')
        else: raise ValueError('destination already exists')
    private(api,token)
    body=dict(tag_name=tag,target_commitish=target,name=tag,body='Q10 disposable runtime only; NOT_ADOPTED; '+rev+'; '+pins['archive_sha'],draft=True,prerelease=True,make_latest='false')
    rel=api(token,'POST',BASE+'/releases',json.dumps(body).encode()); check_release(rel,tag,True); rid=rel['id']
    private(api,token)
    a=api(token,'POST','https://uploads.github.com/repos/'+DEST+f'/releases/{rid}/assets?name='+NAME,blob,'application/zip');check_asset(a,len(blob),pins['archive_sha'])
    url=BASE+'/releases/assets/'+str(a['id'])
    need(api(token,'GET',url,binary=True,limit=len(blob))==blob,'draft readback')
    private(api,token)
    rel=api(token,'PATCH',BASE+'/releases/'+str(rid),json.dumps(dict(draft=False,prerelease=True,make_latest='false')).encode());check_release(rel,tag,False);need(rel['id']==rid,'release ID')
    pins.update(release_id=rid,asset_id=a['id'])
    private(api,token);need(bound_asset(api,token,pins,tag)==url,'final asset URL')
    need(api(token,'GET',url,binary=True,limit=len(blob))==blob,'final readback');private(api,token)
    return pins

def receive(api,token,env,event,pins):
    run,rev=admit(env,event,token)
    need(pins.get('run')==run and pins.get('revision')==rev,'same workflow run binding')
    release_ids(pins)
    size=pins.get('size'); need(type(size) is int and 0<size<=LIMIT+16384,'size cap')
    need(all(isinstance(pins.get(k),str) and re.fullmatch('[0-9a-f]{64}',pins[k]) for k in ('archive_sha','native_sha')),'digest pins')
    private(api,token); tag=tag_for(run)
    url=bound_asset(api,token,pins,tag)
    raw=api(token,'GET',url,binary=True,limit=size)
    verify(raw,**checkpoint_pins(pins));private(api,token)
    return raw
