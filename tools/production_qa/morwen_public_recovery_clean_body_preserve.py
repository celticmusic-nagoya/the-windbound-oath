"""Detached clean body package. Existing private Release transport only.

No production lease, canonical pointer, prior native input, public artifact or
privilege change. The existing protected environment must authorize the job.
"""
import hashlib,io,json,math,os,re,sys,zipfile
from pathlib import Path
import morwen_public_recovery_clean_package as native

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'private-preservation'))
from release_transport import request, TransportError

REPO='celticmusic-nagoya/the-windbound-oath'
DEST=REPO+'-handoff'
BASE='https://api.github.com/repos/'+DEST
ACTIVATION='[MORWEN-CLEAN-DIAGNOSTIC-C33]'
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
    for n in ('body-before','body-pre-edit','body-head-after','body-saved','body-reopened','body-reopened-panel'):
        raw=native.read_regular(ev/(n+'.png'),native.PNG_CAP);native.png_evidence(raw)
        out[n+'.png']=raw
    out['receipt.json']=json.dumps(dict(status='FIRST_NATIVE_MORPH_SAVED_REOPENED_NOT_ADOPTED',
        candidate_sha256=native.sha(b),fresh_standard_sha256=native.sha(a),native_members=mb,
        source_native=None,restored_from=dict(run=SOURCE_RUN,revision=SOURCE_REVISION,zip_sha256=SOURCE_SHA),source_design='Official Layer0; 6.25 heads target; no calibrated fit yet',
        morph=morph,run_id=os.environ['GITHUB_RUN_ID'],revision=os.environ['CANDIDATE_REVISION'],
        formal_adoption=False,independent_art_qa='NOT_RUN',head_ratio='NOT_MEASURED',
        limitations=['One bounded native Head Size sensitivity edit, not a finished Layer0 body.',
                     'Other body and face controls, hair, apparel and D4 remain pending.',
                     'Native checkpoint preserved before separate camera observation; calibrated views NOT_RUN.']),sort_keys=True).encode()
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

def publish_clean_body(raw, token, run_id, revision, request_id, api, *, stage='morph'):
    """Fixed clean-body scope using the existing release_transport.request protocol.
    Keep the reviewed legacy transfer_private_release.py and its pin unchanged.
    Caller must first validate pack() and pass the reviewed main admission gate.
    """
    need(bool(token) and all(re.fullmatch(r'[1-9][0-9]{0,19}', v) for v in (run_id, request_id))
         and re.fullmatch(r'[0-9a-f]{40}', revision) and 0<len(raw)<=native.CAP)
    digest=native.sha(raw)
    need(stage in ('standard','morph','locator-diagnostic','camera-observation','failure-diagnostic'))
    prefix,name={
        'standard':('morwen-clean-standard-native-run-', 'Morwen-clean-standard-native.zip'),
        'morph':('morwen-clean-body-native-run-', 'Morwen-clean-body-native.zip'),
        'locator-diagnostic':('morwen-clean-locator-diagnostic-run-', 'Morwen-clean-locator-diagnostic.zip'),
        'camera-observation':('morwen-clean-camera-observation-run-', 'Morwen-clean-camera-observation.zip'),
        'failure-diagnostic':('morwen-clean-failure-diagnostic-run-', 'Morwen-clean-failure-diagnostic.zip'),
    }[stage]
    tag=prefix+run_id
    def private():
        repo=api(token,'GET',BASE)
        need(repo.get('full_name')==DEST and repo.get('private') is True and repo.get('id')==1420925740)
    private()
    ref=api(token,'GET',BASE+'/git/ref/heads/main')
    target=ref.get('object',{}).get('sha','')
    need(ref.get('ref')=='refs/heads/main' and ref.get('object',{}).get('type')=='commit'
         and re.fullmatch(r'[0-9a-f]{40}',target))
    for page in range(1,21):
        rows=api(token,'GET',BASE+f'/releases?per_page=100&page={page}')
        need(isinstance(rows,list) and len(rows)<=100 and not any(row.get('tag_name')==tag for row in rows))
        if len(rows)<100: break
    else: raise ValueError('release inventory incomplete')
    for endpoint in ('/releases/tags/'+tag,'/git/ref/tags/'+tag):
        try: api(token,'GET',BASE+endpoint)
        except TransportError as exc: need(exc.status==404)
        else: raise ValueError('destination already exists')
    notes=f'Private detached clean {stage} candidate, NOT_ADOPTED. Run {run_id}; request {request_id}; revision {revision}; ZIP SHA256 {digest}.'
    payload=dict(tag_name=tag,target_commitish=target,name=tag,body=notes,draft=True,prerelease=True,make_latest='false')
    private()
    rel=api(token,'POST',BASE+'/releases',json.dumps(payload).encode())
    rid=rel.get('id')
    need(type(rid) is int and rid>0 and rel.get('tag_name')==tag and rel.get('draft') is True)
    private()
    asset=api(token,'POST','https://uploads.github.com/repos/'+DEST+f'/releases/{rid}/assets?name={name}',raw,'application/zip')
    aid=asset.get('id')
    need(type(aid) is int and aid>0 and asset.get('name')==name and asset.get('state')=='uploaded'
         and asset.get('size')==len(raw) and asset.get('digest')=='sha256:'+digest)
    url=BASE+f'/releases/assets/{aid}'
    need(api(token,'GET',url,binary=True,limit=len(raw))==raw)
    private()
    rel=api(token,'PATCH',BASE+f'/releases/{rid}',json.dumps(dict(draft=False,prerelease=True,make_latest='false')).encode())
    need(rel.get('id')==rid and rel.get('tag_name')==tag and rel.get('draft') is False and rel.get('prerelease') is True)
    private()
    need(api(token,'GET',url,binary=True,limit=len(raw))==raw)
    return dict(scope='PRIVATE_CANDIDATE_READBACK_VERIFIED',release_id=rid,asset_id=aid,
                sha256=digest,bytes=len(raw),run_id=run_id,request_id=request_id,adoption='NOT_ADOPTED')

# Immutable newly created standard, preserved by C24 before the failed morph.
SOURCE_RUN='46773558308'
SOURCE_REVISION='ca1a24dd49de2b77f6cc54a45f63fc22a8dea0ab'
SOURCE_RELEASE=465626733
SOURCE_ASSET=819811711
SOURCE_SIZE=7399695
SOURCE_SHA='41caf4f88807a3d6402bbd850f9fd165798c09449be9625702325ddd09f8837b'
SOURCE_TAG='morwen-clean-standard-native-run-'+SOURCE_RUN
SOURCE_NAME='Morwen-clean-standard-native.zip'

def restore_bytes(raw):
    need(len(raw)==SOURCE_SIZE and native.sha(raw)==SOURCE_SHA)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        names={'Morwen-clean-standard-not-adopted.vroid','receipt.json','SHA256SUMS.json'}
        names.update(n+ext for n in native.STAGES for ext in ('.png','.txt'))
        need(len(infos)==len(names) and set(z.namelist())==names
             and all(not i.is_dir() and not i.flag_bits&1 for i in infos)
             and sum(i.file_size for i in infos)<=native.CAP and z.testzip() is None)
        hashes=native.unique_json(z.read('SHA256SUMS.json'))
        need(set(hashes)==names-{'SHA256SUMS.json'}
             and all(native.sha(z.read(n))==v for n,v in hashes.items()))
        receipt=native.unique_json(z.read('receipt.json'))
        data=z.read('Morwen-clean-standard-not-adopted.vroid')
        need(receipt['status']==native.STATUS and receipt['run_id']==SOURCE_RUN
             and receipt['revision']==SOURCE_REVISION and receipt['source_native'] is None
             and receipt['formal_adoption'] is False
             and receipt['native_sha256']==native.sha(data)
             and receipt['native_members']==native.native_members(data))
    return data

def restore_standard(root,e,api):
    token=e['DEST_TOKEN']
    repo=api(token,'GET',BASE)
    need(repo.get('full_name')==DEST and repo.get('private') is True and repo.get('id')==1420925740)
    release=api(token,'GET',BASE+'/releases/tags/'+SOURCE_TAG)
    need(release.get('id')==SOURCE_RELEASE and release.get('tag_name')==SOURCE_TAG
         and release.get('draft') is False and release.get('prerelease') is True)
    assets=release.get('assets',[])
    need(len(assets)==1)
    a=assets[0]
    need(a.get('id')==SOURCE_ASSET and a.get('name')==SOURCE_NAME
         and a.get('size')==SOURCE_SIZE and a.get('state')=='uploaded'
         and a.get('digest')=='sha256:'+SOURCE_SHA)
    raw=api(token,'GET',BASE+'/releases/assets/'+str(SOURCE_ASSET),binary=True,limit=SOURCE_SIZE)
    data=restore_bytes(raw)
    p=root/'restored-standard.bin'
    marker=root/'standard-private-receipt.json'
    need(not p.exists() and not p.is_symlink() and not marker.exists() and not marker.is_symlink())
    with p.open('xb') as f: f.write(data)
    need(p.read_bytes()==data)
    with marker.open('x',encoding='utf-8') as f:
        json.dump(dict(scope='PRIVATE_CANDIDATE_READBACK_VERIFIED',stage='standard',
                       run_id=e['GITHUB_RUN_ID'],revision=e['CANDIDATE_REVISION'],
                       native_sha256=native.sha(data),source_run=SOURCE_RUN,
                       source_revision=SOURCE_REVISION,source_zip_sha256=SOURCE_SHA),f,sort_keys=True)
    print('CLEAN_STANDARD_EXACT_RESTORE_VERIFIED')

def pack_locator_diagnostic(root,document,e):
    # Retain only allowlisted pre-mutation screen evidence; no native files or raw command logs.
    ev=root/'evidence'
    need(root.is_dir() and not root.is_symlink() and root.stat().st_mode&0o077==0
         and ev.is_dir() and not ev.is_symlink())
    need(native.read_regular(ev/'body-stage.txt',128).decode().strip()=='BODY_HEAD_SIZE_LOCATE')
    for name in ('body-candidate.vroid','body-morph.json'):
        need(not (ev/name).exists() and not (ev/name).is_symlink())
    a=native.read_regular(ev/'model.vroid',native.MODEL_CAP)
    need(a==native.read_regular(ev/'standard-before-body.vroid',native.MODEL_CAP)
         ==native.read_regular(document,native.MODEL_CAP))
    marker=native.unique_json(native.read_regular(root/'standard-private-receipt.json',16384))
    need(marker.get('scope')=='PRIVATE_CANDIDATE_READBACK_VERIFIED'
         and marker.get('stage')=='standard' and marker.get('run_id')==e['GITHUB_RUN_ID']
         and marker.get('revision')==e['CANDIDATE_REVISION']
         and marker.get('native_sha256')==native.sha(a)
         and marker.get('source_run')==SOURCE_RUN and marker.get('source_revision')==SOURCE_REVISION
         and marker.get('source_zip_sha256')==SOURCE_SHA)
    attempts=native.read_regular(ev/'body-locator-attempts.tsv',16384)
    allowed={'ROW_LABEL_ABSENT','ROW_LABEL_AMBIGUOUS','ROW_VALUE_ABSENT','ROW_VALUE_AMBIGUOUS',
             'ROW_VALUE_OUTSIDE_PROBE_RANGE','ROW_ARGS','ROW_AGREEMENT_FAILED','ROW_IMAGE_INVALID',
             'ROW_VISION_ERROR','ROW_UNEXPECTED_EXIT'}
    lines=attempts.decode().splitlines()
    need(1<=len(lines)<=9)
    out={'body-locator-attempts.tsv':attempts}
    for i,line in enumerate(lines):
        fields=line.split('\t')
        need(len(fields)==3 and fields[0]==f'body-before-{i}' and re.fullmatch(r'[1-9][0-9]{0,2}',fields[1])
             and fields[2] in allowed and int(fields[1])<=255)
        shot='body-before' if i==0 else fields[0]
        png=native.read_regular(ev/(shot+'.png'),native.PNG_CAP); native.png_evidence(png)
        txt=native.read_regular(ev/(shot+'.txt'),65536); txt.decode('utf-8')
        out[shot+'.png']=png;out[shot+'.txt']=txt
    out['receipt.json']=json.dumps(dict(status='LOCATOR_DIAGNOSTIC_ONLY_NOT_ADOPTED',
        run_id=e['GITHUB_RUN_ID'],revision=e['CANDIDATE_REVISION'],stage='BODY_HEAD_SIZE_LOCATE',
        source_run=SOURCE_RUN,source_revision=SOURCE_REVISION,source_release=SOURCE_RELEASE,
        source_zip_sha256=SOURCE_SHA,native_sha256=native.sha(a),native_unchanged=True,
        formal_adoption=False,attempt_count=len(lines)),sort_keys=True).encode()
    out['SHA256SUMS.json']=json.dumps({n:native.sha(v) for n,v in out.items()},sort_keys=True).encode()
    need(sum(map(len,out.values()))<=native.CAP-65536)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as z:
        for n in sorted(out):
            i=zipfile.ZipInfo(n); i.external_attr=0o100600<<16; z.writestr(i,out[n])
    raw=buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(len(raw)<=native.CAP and z.testzip() is None and set(z.namelist())==set(out)
             and all(z.read(n)==v for n,v in out.items()))
    return raw

def pack_camera_observation(root,document,e):
    # Preserve only measured observed screens, never assert nominal angle or a completed revolution.
    ev=root/'evidence'
    need(root.is_dir() and not root.is_symlink() and root.stat().st_mode&0o077==0 and ev.is_dir() and not ev.is_symlink())
    need(native.read_regular(ev/'body-stage.txt',128).decode().strip()=='BODY_FIRST_MORPH_SAVED_REOPENED')
    data=native.read_regular(ev/'body-candidate.vroid',native.MODEL_CAP)
    need(data==native.read_regular(document,native.MODEL_CAP))
    marker=native.unique_json(native.read_regular(root/'morph-private-receipt.json',16384))
    need(marker.get('scope')=='PRIVATE_CANDIDATE_READBACK_VERIFIED' and marker.get('stage')=='morph'
         and marker.get('run_id')==e['GITHUB_RUN_ID'] and marker.get('revision')==e['CANDIDATE_REVISION']
         and marker.get('native_sha256')==native.sha(data)
         and type(marker.get('release_id')) is int and marker['release_id']>0
         and type(marker.get('asset_id')) is int and marker['asset_id']>0)
    status=native.read_regular(ev/'camera-stage.txt',128).decode().strip()
    need(status in ('HOLD_NO_CHANGE','RETURN_SIMILAR_UNVERIFIED','HOLD_OBSERVATION_BUDGET'))
    trace=native.read_regular(ev/'camera-observations.tsv',16384)
    lines=trace.decode().splitlines()
    need(1<=len(lines)<=33 and lines[0]=='0\tINITIAL_UNVERIFIED\t0\t0')
    out={'camera-observations.tsv':trace}
    departed=False
    for i,line in enumerate(lines):
        fields=line.split('\t')
        need(len(fields)==4 and fields[0]==str(i))
        if i:
            d,o=map(float,fields[2:])
            need(all(math.isfinite(x) and 0<=x<=1 for x in (d,o)))
            expected=('HOLD_NO_CHANGE' if d<.004 else 'RETURN_SIMILAR_UNVERIFIED' if departed and o<.006
                      else 'CHANGED_DEPARTED' if o>=.018 else 'CHANGED')
            need(fields[1]==expected)
            if expected=='CHANGED_DEPARTED': departed=True
            if expected in ('HOLD_NO_CHANGE','RETURN_SIMILAR_UNVERIFIED'):
                need(i==len(lines)-1 and status==expected)
        shot=f'camera-view-{i}.png'
        png=native.read_regular(ev/shot,native.PNG_CAP);native.png_evidence(png)
        out[shot]=png
    need((status=='HOLD_OBSERVATION_BUDGET' and lines[-1].split('\t')[1] in ('INITIAL_UNVERIFIED','CHANGED','CHANGED_DEPARTED'))
         or lines[-1].split('\t')[1]==status)
    out['receipt.json']=json.dumps(dict(status=status,scope='OBSERVATION_ONLY',orientation='UNCLASSIFIED',
        run_id=e['GITHUB_RUN_ID'],revision=e['CANDIDATE_REVISION'],native_sha256=native.sha(data),
        morph_release_id=marker['release_id'],morph_asset_id=marker['asset_id'],frame_count=len(lines),
        formal_adoption=False,thresholds='PROVISIONAL_VIEWPORT_DIFFERENCE_NOT_POSE_MEASUREMENT'),sort_keys=True).encode()
    out['SHA256SUMS.json']=json.dumps({n:native.sha(v) for n,v in out.items()},sort_keys=True).encode()
    need(sum(map(len,out.values()))<=native.CAP-65536)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as z:
        for n in sorted(out):
            i=zipfile.ZipInfo(n);i.external_attr=0o100600<<16;z.writestr(i,out[n])
    raw=buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(len(raw)<=native.CAP and z.testzip() is None and set(z.namelist())==set(out)
             and all(z.read(n)==v for n,v in out.items()))
    return raw

# Failure evidence is not a native checkpoint and never authorizes reuse of an
# ambiguous in-memory edit. Only already-observed, exact-hash captures qualify.
BODY_SHOT=r'body-(?:before(?:-[1-8])?|pre-edit|edit-(?:hover|focus(?:-2)?|typed|cancel|paste-(?:hover|focus(?:-2)?)|pasted)|head-after|save-menu|saved|reopen-menu|home|open|open-selected|reopened|reopened-panel(?:-[1-8])?)'
CAMERA_SHOT=r'camera-(?:before-front|view-(?:[0-9]|[12][0-9]|3[0-2]))'
CAPTURE_STAGE=r'CAPTURE_(?:FOCUS|SHOT|FALLBACK|POST_FOCUS|OCR|CHECK)_'
BODY_STOPS={'BODY_PANEL_FOCUS','BODY_HEAD_SIZE_LOCATE','BODY_HEAD_SIZE_EDIT','BODY_HEAD_SIZE_READBACK',
            'BODY_SAVE','BODY_REOPEN','BODY_REOPEN_VALUE'}
CAMERA_STOPS={'CAMERA_START','CAMERA_MOVE','CAMERA_COMPARE','HOLD_NO_CHANGE',
              'RETURN_SIMILAR_UNVERIFIED','HOLD_OBSERVATION_BUDGET'}

def pack_failure_diagnostic(root,document,e,kind):
    ev=root/'evidence'
    need(root.is_dir() and not root.is_symlink() and root.stat().st_mode&0o077==0
         and ev.is_dir() and not ev.is_symlink() and kind in ('body','camera'))
    stage=native.read_regular(ev/(kind+'-stage.txt'),128).decode().strip()
    pat=BODY_SHOT if kind=='body' else CAMERA_SHOT
    need(stage in (BODY_STOPS if kind=='body' else CAMERA_STOPS)
         or re.fullmatch(CAPTURE_STAGE+pat,stage))
    # Standard remains the immutable restored input. Camera additionally requires
    # a verified, privately preserved edited checkpoint and unchanged disk copy.
    original=native.read_regular(ev/'model.vroid',native.MODEL_CAP)
    need(original==native.read_regular(ev/'standard-before-body.vroid',native.MODEL_CAP))
    marker=native.unique_json(native.read_regular(root/'standard-private-receipt.json',16384))
    need(marker.get('scope')=='PRIVATE_CANDIDATE_READBACK_VERIFIED'
         and marker.get('stage')=='standard' and marker.get('run_id')==e['GITHUB_RUN_ID']
         and marker.get('revision')==e['CANDIDATE_REVISION']
         and marker.get('native_sha256')==native.sha(original)
         and marker.get('source_run')==SOURCE_RUN and marker.get('source_revision')==SOURCE_REVISION
         and marker.get('source_zip_sha256')==SOURCE_SHA)
    data=original
    morph_ref=None
    if kind=='camera':
        need(native.read_regular(ev/'body-stage.txt',128).decode().strip()=='BODY_FIRST_MORPH_SAVED_REOPENED')
        data=native.read_regular(ev/'body-candidate.vroid',native.MODEL_CAP)
        m=native.unique_json(native.read_regular(root/'morph-private-receipt.json',16384))
        need(m.get('scope')=='PRIVATE_CANDIDATE_READBACK_VERIFIED' and m.get('stage')=='morph'
             and m.get('run_id')==e['GITHUB_RUN_ID'] and m.get('revision')==e['CANDIDATE_REVISION']
             and m.get('native_sha256')==native.sha(data)
             and type(m.get('release_id')) is int and m['release_id']>0
             and type(m.get('asset_id')) is int and m['asset_id']>0)
        morph_ref=dict(release_id=m['release_id'],asset_id=m['asset_id'])
    # Ambiguous local saved bytes are explicitly quarantined; never package them.
    current=native.read_regular(document,native.MODEL_CAP)
    if kind=='camera': need(current==data)
    journal=ev/'verified-captures.jsonl'
    records=[]
    if journal.exists() or journal.is_symlink():
        lines=native.read_regular(journal,65536).decode().splitlines()
        need(len(lines)<=100)
        seen=set()
        for line in lines:
            d=native.unique_json(line)
            need(set(d)=={'shot','png','ocr'} and isinstance(d['shot'],str)
                 and re.fullmatch('(?:'+BODY_SHOT+'|'+CAMERA_SHOT+')',d['shot'])
                 and d['shot'] not in seen
                 and all(isinstance(d[k],str) and re.fullmatch('[0-9a-f]{64}',d[k]) for k in ('png','ocr')))
            seen.add(d['shot'])
            if re.fullmatch(pat,d['shot']): records.append(d)
    # Retain the first and last five completed captures, within the existing cap.
    # Never consume a capture without its post-focus/OCR journal entry.
    chosen=records if len(records)<=6 else records[:1]+records[-5:]
    if kind=='body':
        # Always retain the actual input sequence and its pre-edit baseline.
        # Bounded by the nine explicit edit shot names plus the existing six.
        selected={d['shot'] for d in chosen}
        chosen=[d for d in records if d['shot'] in selected or
                d['shot']=='body-pre-edit' or d['shot'].startswith('body-edit-')]
    out={}
    for d in chosen:
        n=d['shot']
        png=native.read_regular(ev/(n+'.png'),native.PNG_CAP); native.png_evidence(png)
        txt=native.read_regular(ev/(n+'.txt'),65536);txt.decode('utf-8')
        need(native.sha(png)==d['png'] and native.sha(txt)==d['ocr'])
        out[n+'.png']=png;out[n+'.txt']=txt
    # Preserve bounded process exit codes and navigation decisions as well as pixels.
    # These are diagnostics, never proof of a successful edit or pose.
    if kind=='body':
        f=ev/'body-locator-attempts.tsv'
        if f.exists() or f.is_symlink():
            raw=native.read_regular(f,16384)
            lines=raw.decode().splitlines()
            need(1<=len(lines)<=32)
            reasons={'ROW_LABEL_ABSENT','ROW_LABEL_AMBIGUOUS','ROW_VALUE_ABSENT','ROW_VALUE_AMBIGUOUS',
                     'ROW_VALUE_OUTSIDE_PROBE_RANGE','ROW_ARGS','ROW_AGREEMENT_FAILED','ROW_IMAGE_INVALID',
                     'ROW_VISION_ERROR','ROW_UNEXPECTED_EXIT'}
            for line in lines:
                fields=line.split('\t')
                need(len(fields)==3 and re.fullmatch(r'body-(?:before-[0-8]|pre-edit|edit-(?:hover|focus(?:-2)?|typed|cancel|paste-(?:hover|focus(?:-2)?)|pasted)|head-after|reopened-panel(?:-[1-8])?)',fields[0])
                     and re.fullmatch(r'(?:0|[1-9][0-9]{0,2})',fields[1]) and int(fields[1])<=255
                     and ((fields[1]=='0' and fields[2]=='ROW_OK') or (fields[1]!='0' and fields[2] in reasons)))
            out[f.name]=raw
        f=ev/'body-nav-reason.txt'
        if f.exists() or f.is_symlink():
            raw=native.read_regular(f,128)
            need(raw.decode().strip() in ('SCROLL_DOWN_2','SCROLL_UP_2','SCROLL_DOWN_4','SCROLL_UP_4',
                 'HOLD_NO_BODY_ANCHORS','HOLD_VISIBLE_TARGET','HOLD_TARGET_BETWEEN_ANCHORS','HOLD_SCROLL_NO_PROGRESS',
                 'ADAPT_HOVER_DOWN', 'ADAPT_HOVER_UP', 'ADAPT_BODY_SHORTCUT', 'ADAPT_BODY_MOUSE', 'ADAPT_PANEL_TOGGLE', 'ADAPT_REOBSERVE', 'ADAPT_CLEAR_HOVER', 'HOLD_RECOVERY_EXHAUSTED', 'HOLD_UNSAFE_SCREEN'))
            out[f.name]=raw
        f=ev/'body-nav-actions.tsv'
        if f.exists() or f.is_symlink():
            raw=native.read_regular(f,8192)
            lines=raw.decode().splitlines()
            need(1<=len(lines)<=32)
            actions={'SCROLL_DOWN_2','SCROLL_UP_2','SCROLL_DOWN_4','SCROLL_UP_4',
                     'ADAPT_HOVER_DOWN','ADAPT_HOVER_UP','ADAPT_BODY_SHORTCUT','ADAPT_BODY_MOUSE',
                     'ADAPT_PANEL_TOGGLE','ADAPT_REOBSERVE','ADAPT_CLEAR_HOVER'}
            for line in lines:
                fields=line.split('\t')
                need(len(fields)==3 and re.fullmatch(r'body-(?:before|reopened-panel)(?:-[1-8])?',fields[0])
                     and fields[1] in actions and re.fullmatch(r'(?:0|[1-9][0-9]{0,2})',fields[2]) and int(fields[2])<=255)
            out[f.name]=raw
        f=ev/'body-input-actions.tsv'
        if f.exists() or f.is_symlink():
            raw=native.read_regular(f,2048)
            lines=raw.decode().splitlines()
            allowed={'click\tFIELD_LOCAL_CHANGE','click\tFIELD_FOCUS_UNCONFIRMED',
                     'double-click\tFIELD_LOCAL_CHANGE','double-click\tFIELD_FOCUS_UNCONFIRMED',
                     'KEYS\tTARGET_VISIBLE','KEYS\tTARGET_MISMATCH','CANCEL\tORIGINAL_VISIBLE',
                     'PASTE\tTARGET_VISIBLE','PASTE\tTARGET_MISMATCH','STOP\tHOLD_FIELD_NOT_FOCUSED'}
            need(1<=len(lines)<=10 and all(line in allowed for line in lines))
            out[f.name]=raw
        f=ev/'body-panel-motion.tsv'
        if f.exists() or f.is_symlink():
            raw=native.read_regular(f,4096)
            lines=raw.decode().splitlines()
            need(1<=len(lines)<=16)
            for line in lines:
                fields=line.split('\t')
                need(len(fields)==2 and re.fullmatch(r'body-(?:before|reopened-panel)-[1-8]',fields[0])
                     and fields[1] in ('PANEL_ANCHORS_STATIONARY','PANEL_ANCHORS_MOVED_UP','PANEL_ANCHORS_MOVED_DOWN',
                     'PANEL_INSUFFICIENT_ANCHORS','PANEL_INCONSISTENT_MOTION','PANEL_MOTION_UNCERTAIN','PANEL_OBSERVATION_INVALID'))
            out[f.name]=raw
    else:
        f=ev/'camera-observations.tsv'
        if f.exists() or f.is_symlink():
            raw=native.read_regular(f,16384)
            lines=raw.decode().splitlines()
            need(1<=len(lines)<=33 and lines[0]=='0\tINITIAL_UNVERIFIED\t0\t0')
            for i,line in enumerate(lines[1:],1):
                fields=line.split('\t')
                need(len(fields)==4 and fields[0]==str(i) and fields[1] in ('HOLD_NO_CHANGE',
                     'RETURN_SIMILAR_UNVERIFIED','CHANGED_DEPARTED','CHANGED')
                     and all(math.isfinite(float(v)) and 0<=float(v)<=1 for v in fields[2:]))
            out[f.name]=raw
    receipt=dict(status='FAILURE_DIAGNOSTIC_ONLY_NOT_ADOPTED',kind=kind,stage=stage,
        run_id=e['GITHUB_RUN_ID'],revision=e['CANDIDATE_REVISION'],source_run=SOURCE_RUN,
        source_revision=SOURCE_REVISION,source_zip_sha256=SOURCE_SHA,
        verified_checkpoint_sha256=native.sha(data),local_disk_matches_checkpoint=(current==data),
        in_memory_edit_state='UNVERIFIED_DO_NOT_REUSE',morph_reference=morph_ref,
        orientation='UNCLASSIFIED',available_verified_captures=len(records),
        retained_verified_captures=[d['shot'] for d in chosen],formal_adoption=False)
    out['receipt.json']=json.dumps(receipt,sort_keys=True).encode()
    out['SHA256SUMS.json']=json.dumps({n:native.sha(v) for n,v in out.items()},sort_keys=True).encode()
    need(sum(map(len,out.values()))<=native.CAP-65536)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as z:
        for n in sorted(out):
            i=zipfile.ZipInfo(n);i.external_attr=0o100600<<16;z.writestr(i,out[n])
    raw=buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(len(raw)<=native.CAP and z.testzip() is None and set(z.namelist())==set(out)
             and all(z.read(n)==v for n,v in out.items()))
    return raw

def main():
    e=gate()
    if sys.argv[1:] == ['preflight']:
        print('CLEAN_BODY_PRIVATE_DESTINATION_AUTHORIZED');return
    root=Path(e['RUNNER_TEMP'])/'morwen-clean-qualification'
    need(root.is_dir() and not root.is_symlink() and root.stat().st_mode&0o077==0)
    if sys.argv[1:] in (['preserve-body-failure'],['preserve-camera-failure']):
        kind='body' if sys.argv[1]=='preserve-body-failure' else 'camera'
        raw=pack_failure_diagnostic(root,Path.home()/'Documents/model.vroid',e,kind)
        need(raw==pack_failure_diagnostic(root,Path.home()/'Documents/model.vroid',e,kind))
        result=publish_clean_body(raw,e['DEST_TOKEN'],e['GITHUB_RUN_ID'],e['CANDIDATE_REVISION'],
                                  '7307351529',request,stage='failure-diagnostic')
        need(result['scope']=='PRIVATE_CANDIDATE_READBACK_VERIFIED')
        print('CLEAN_FAILURE_DIAGNOSTIC_PRIVATE_READBACK_VERIFIED')
        return
    if sys.argv[1:]==['preserve-camera-observation']:
        raw=pack_camera_observation(root,Path.home()/'Documents/model.vroid',e)
        need(raw==pack_camera_observation(root,Path.home()/'Documents/model.vroid',e))
        result=publish_clean_body(raw,e['DEST_TOKEN'],e['GITHUB_RUN_ID'],e['CANDIDATE_REVISION'],
                                  '7307351529',request,stage='camera-observation')
        need(result['scope']=='PRIVATE_CANDIDATE_READBACK_VERIFIED')
        print('CLEAN_CAMERA_OBSERVATION_PRIVATE_READBACK_VERIFIED')
        return
    if sys.argv[1:]==['preserve-locator-diagnostic']:
        stage_file=root/'evidence/body-stage.txt'
        if not stage_file.is_file() or stage_file.is_symlink() or stage_file.read_text().strip()!='BODY_HEAD_SIZE_LOCATE':
            print('CLEAN_LOCATOR_DIAGNOSTIC_NOT_APPLICABLE')
            return
        raw=pack_locator_diagnostic(root,Path.home()/'Documents/model.vroid',e)
        need(raw==pack_locator_diagnostic(root,Path.home()/'Documents/model.vroid',e))
        result=publish_clean_body(raw,e['DEST_TOKEN'],e['GITHUB_RUN_ID'],e['CANDIDATE_REVISION'],
                                  '7307351529',request,stage='locator-diagnostic')
        need(result['scope']=='PRIVATE_CANDIDATE_READBACK_VERIFIED')
        print('CLEAN_LOCATOR_DIAGNOSTIC_PRIVATE_READBACK_VERIFIED')
        return
    if sys.argv[1:]==['restore-standard']:
        restore_standard(root,e,request)
        return
    if sys.argv[1:]==['preserve-standard']:
        # This already-qualified pack() verifies the source-free save/reopen.
        # Persist it before attempting any new, unqualified morphology edit.
        def package():
            return native.pack(root,Path.home()/'Documents/model.vroid',
                               e['GITHUB_RUN_ID'],e['CANDIDATE_REVISION'])
        stage='standard'
    else:
        need(sys.argv[1:]==['preserve'])
        # The standard checkpoint must already have been remotely read back.
        marker=native.unique_json(native.read_regular(root/'standard-private-receipt.json',16384))
        need(marker.get('scope')=='PRIVATE_CANDIDATE_READBACK_VERIFIED'
             and marker.get('run_id')==e['GITHUB_RUN_ID']
             and marker.get('revision')==e['CANDIDATE_REVISION']
             and marker.get('stage')=='standard'
             and marker.get('native_sha256')==native.sha(native.read_regular(root/'evidence/model.vroid',native.MODEL_CAP)))
        def package():
            return pack(root)
        stage='morph'
    raw=package()
    need(raw==package())
    result=publish_clean_body(raw,e['DEST_TOKEN'],e['GITHUB_RUN_ID'],
                              e['CANDIDATE_REVISION'],'7307351529',request,stage=stage)
    need(result['scope']=='PRIVATE_CANDIDATE_READBACK_VERIFIED')
    if stage=='standard':
        result.update(stage=stage,revision=e['CANDIDATE_REVISION'],
                      native_sha256=native.sha(native.read_regular(root/'evidence/model.vroid',native.MODEL_CAP)))
        with (root/'standard-private-receipt.json').open('x',encoding='utf-8') as f:
            json.dump(result,f,sort_keys=True)
        print('CLEAN_STANDARD_PRIVATE_READBACK_VERIFIED')
    else:
        result.update(stage='morph',revision=e['CANDIDATE_REVISION'],
                      native_sha256=native.sha(native.read_regular(root/'evidence/body-candidate.vroid',native.MODEL_CAP)))
        with (root/'morph-private-receipt.json').open('x',encoding='utf-8') as f:
            json.dump(result,f,sort_keys=True)
        print('CLEAN_BODY_PRIVATE_READBACK_VERIFIED')

if __name__=='__main__':
    try:main()
    except Exception:
        print('CLEAN_BODY_PRIVATE_PRESERVATION_BLOCKED')
        raise SystemExit(1) from None
