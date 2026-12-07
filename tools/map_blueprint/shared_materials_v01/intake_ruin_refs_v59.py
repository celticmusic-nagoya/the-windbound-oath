"""Recover exact main 2D ruins references, not new art. No source mutation."""
import hashlib,json,subprocess,sys
from pathlib import Path
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
# Current source intake: only existing public main event art; legacy V59
# references remain available with --legacy-ruin-refs (historical lock unchanged).
EVENT_REF='829a9773b8c5da31ce245a0f0ebb6e476bceacf1'
EVENT_LOCKS={
 'cg02_fathers_sword_break_landscape_16x9.png':'7b6c48344f9cb3a698a5ee0cd9ce6f5654b20e2a',
 'cg02_fathers_sword_break_portrait_9x16.png':'7962d1fd2fe2a0c86123b8afe21863e5f5d6f9a4',
 'cg03_fiona_wind_dance_landscape_16x9.png':'d8b8899ef12167f31a570b06f9a0ab6ce1b81409',
 'cg03_fiona_wind_dance_portrait_9x16.png':'706adcd1ee8aafdec974277a466a1a5c3fde9819',
 'cg04_rue_intervention_landscape_16x9.png':'abb8807d9de6d0473d82a150cecd7860993914cf',
 'cg04_rue_intervention_portrait_9x16.png':'5f5d07c606ee67102783fb0d21c40c1ee5bd9fff',
 'cg05_oath_sword_contract_landscape_16x9.png':'d228a53d0c12b097365d73e973cb289fdcf06ec7',
 'cg05_oath_sword_contract_portrait_9x16.png':'5decd4cb0044195b1357137633d239ba2f0974ec',
}
def event_record(name, data, lock):
    if len(data)<33 or data[:8]!=b'\x89PNG\r\n\x1a\n' or data[12:16]!=b'IHDR':
        raise ValueError('not a PNG: '+name)
    blob=hashlib.sha1(('blob '+str(len(data))+'\0').encode()+data).hexdigest()
    if blob!=lock: raise ValueError('blob mismatch: '+name)
    width=int.from_bytes(data[16:20],'big');height=int.from_bytes(data[20:24],'big')
    if min(width,height)<1 or (('landscape' in name)!=(width>height)):
        raise ValueError('unexpected orientation: '+name)
    return dict(path='img/events/'+name,git_blob=blob,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),width=width,height=height)
def recover_event_cgs(out):
    if any(out.iterdir()): raise ValueError('nonempty output directory')
    verified=[]
    for name,lock in EVENT_LOCKS.items():
        data=subprocess.check_output(['git','show',EVENT_REF+':img/events/'+name])
        verified.append((event_record(name,data,lock),data))
    for record,data in verified:
        p=out/record['path'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        if hashlib.sha256(p.read_bytes()).hexdigest()!=record['sha256']: raise ValueError('readback mismatch')
    (out/'manifest.json').write_text(json.dumps(dict(main=EVENT_REF,scope='existing public event CG only',files=[r for r,_ in verified]),indent=2)+'\n')
    print('verified',len(verified),'public event CG files')
# Independent village reference recovery. No private or native asset transport.
VILLAGE_REF='ccbc1944a19f7ae6ea110fe6a02ba7c38cbb5482'
VILLAGE_PATH='assets/approved/world/rilde_village.png'
VILLAGE_BLOB='6eba88e7d05404f6beb2a7353511d6c12102a772'
VILLAGE_SHA='c55af0770e0aa7c876575e57e4016df3280816459efd41f7200fa5ed3b51726a'
def recover_public_village(out):
    if any(out.iterdir()): raise ValueError('nonempty output directory')
    ledger=json.loads(subprocess.check_output(['git','show',VILLAGE_REF+':docs/art/approved-world-event-sha256.json']))
    entries=[x for x in ledger['files'] if x['path']==VILLAGE_PATH]
    if len(entries)!=1 or entries[0]['public_site_allowed'] is not True or entries[0]['sha256']!=VILLAGE_SHA:
        raise ValueError('source permission or hash mismatch')
    data=subprocess.check_output(['git','show',VILLAGE_REF+':'+VILLAGE_PATH])
    record=event_record('rilde_village_landscape.png',data,VILLAGE_BLOB)
    if record['sha256']!=VILLAGE_SHA or record['width']!=1672 or record['height']!=941 or len(data)!=3449240:
        raise ValueError('village source mismatch')
    record['path']=VILLAGE_PATH
    p=out/VILLAGE_PATH;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    if hashlib.sha256(p.read_bytes()).hexdigest()!=VILLAGE_SHA: raise ValueError('readback mismatch')
    (out/'manifest.json').write_text(json.dumps(dict(main=VILLAGE_REF,scope='approved public village daytime art only',files=[record]),indent=2)+'\n')
    print('verified public village reference')
if '--legacy-ruin-refs' not in sys.argv:
    if '--event-cgs' in sys.argv:
        recover_event_cgs(out)
    else:
        recover_public_village(out)
    raise SystemExit(0)
ref='d608469af9457937d22c5e2d4369fcecb1358926'
locks=json.loads(r'''[{"path":"assets/images/environments/moss_ancient_altar_idle_v1.png","git_blob":"9e18809ecb712524b47c9b00ad3ec02734347d08","bytes":3273807},{"path":"data/maps/moss_forest_03_ancient_grove.json","git_blob":"99449f538e07dc31ecc3b6e1f6701709e2d8f7da","bytes":43396},{"path":"docs/art/chatgpt_moss_forest_map_brief.md","git_blob":"dafecdc6919aa40b79b6b0f22c4b8e6edcbc0e64","bytes":25529},{"path":"img/field/moss/art/anc_arch_broken_01.png","git_blob":"2ca644d3e1a5498cc789758ba3a10378ea0d2ee0","bytes":184963},{"path":"img/field/moss/art/anc_boundary_stone_01.png","git_blob":"acb515d3900b75e058646e9ed152f2daacbf009c","bytes":43700},{"path":"img/field/moss/art/anc_boundary_stone_02.png","git_blob":"ca53ad7097356067a2d76939574b1d3a14379d0a","bytes":37437},{"path":"img/field/moss/art/anc_rune_broken_01.png","git_blob":"00e8d9674c4d2fc699a5d10f87f07e6f0bec1fcf","bytes":58719},{"path":"img/field/moss/art/anc_rune_broken_02.png","git_blob":"20e232e0eecdaf593f265c95a13196b989214102","bytes":52863},{"path":"img/field/moss/art/anc_rune_decal_01.png","git_blob":"79998b3d79d7d96cd15285313ce5492ec4d4820d","bytes":102389},{"path":"img/field/moss/art/anc_rune_decal_02.png","git_blob":"906354cc79a89ad9a8047b84195accff7b6dc49f","bytes":103767},{"path":"img/field/moss/art/anc_rune_decal_03.png","git_blob":"734b962c1c6a23f4f528d95b3ae502078024a66b","bytes":109198},{"path":"img/field/moss/art/anc_rune_decal_04.png","git_blob":"7e8eeb5bbdc68f86e0f5de44123cfd52b90da716","bytes":110830},{"path":"img/field/moss/art/anc_shrine_frag_01.png","git_blob":"3d3b4c32dfd4643bf6d073793073d7858a19b2f5","bytes":103513},{"path":"img/field/moss/art/anc_shrine_frag_02.png","git_blob":"71f0b6033c1047d7c0e52ae1efbd0d1dec662247","bytes":61542},{"path":"img/field/moss/art/anc_standing_L_01.png","git_blob":"91f0f7341d091584aed6914b9057432dd7b56644","bytes":77601},{"path":"img/field/moss/art/anc_standing_L_02.png","git_blob":"1f17091940a39aaf4434215a0ed49faef317e104","bytes":71835},{"path":"img/field/moss/art/anc_standing_L_03.png","git_blob":"5829b13c7a5402af4f98cb7f751a1a7d809f0105","bytes":61820},{"path":"img/field/moss/art/anc_stone_marker_old_01.png","git_blob":"cd012a4b99ac858a79bd0a9ee797f3855e309610","bytes":49168},{"path":"img/field/moss/art/ruins_stone_01.png","git_blob":"0ba31d333115075fd4cdc1a123261bca55c693b5","bytes":46245},{"path":"img/field/moss/art/ruins_stone_02.png","git_blob":"b09c4d412d180a5b835b141e27ea61dddb9e565e","bytes":71862},{"path":"js/altar-art.js","git_blob":"396368e80d0e444b01b08b0b168a8056c187df9d","bytes":2222}]''')
for r in locks:
    b=subprocess.check_output(['git','show',ref+':'+r['path']])
    assert len(b)==r['bytes']
    assert hashlib.sha1(('blob '+str(len(b))+'\0').encode()+b).hexdigest()==r['git_blob']
    p=out/r['path'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    r['sha256']=hashlib.sha256(b).hexdigest()
(out/'manifest.json').write_text(json.dumps({'main':ref,'files':locks},indent=2)+'\n')
print('verified',len(locks),'files')
