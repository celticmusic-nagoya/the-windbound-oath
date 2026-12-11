'use strict';
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict'),{execFileSync}=require('node:child_process');
const owner='47f59be88293e1dae628332727ecf376c1c33ce9',main='6ae52ac473e0c0acb43f7a311b4ee36299a79072',candidate='9e6454574e1e7db7d4d3a53b5097839de07e0053';
const inputs={
 'guard.js':[candidate,'js/save-catalog-guard-candidate.js','9be7a7e0835adb456358a4efe49e20156367efae'],
 'patch.cjs':[candidate,'tools/gameplay/save-rollback-r21-patch.cjs','c5e4a055b95affa9597583fdab20e48dd0916e20'],
 'save-slots.js':[owner,'js/save-slots.js','c1336e8083b3f619a104ea6dcf09fdd25f8c6f34'],
 'hidden-checkpoints.js':[owner,'js/hidden-checkpoints.js','c7052a9f7969b74bfca45ac55574f1968e0c95c0'],
 'battle-checkpoint.js':[owner,'js/battle-checkpoint.js','b232066f62083f220bfdf8a5901c0261fb9412e2'],
 'equipment-data.js':[main,'js/data/equipment-data.js','df15a5a0876eb339fee72b0c30760d6f16715ab9']
};
const root=path.resolve(__dirname,'..'),dir=process.argv[2];
const source={};for(const [name,[ref,p,expected]] of Object.entries(inputs)){const b=dir?fs.readFileSync(path.join(dir,name)):execFileSync('git',['show',ref+':'+p],{cwd:root});const sha=crypto.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex');assert.equal(sha,expected,name);source[name]=b.toString('utf8')}
const m={exports:{}};new Function('module',source['patch.cjs'])(m);
// Synthetic anchors only for the two non-storage outputs, which are not executed here.
const patched=m.exports({index:"const SAVE_KEY='windbound_oath_v028';\n  const d=EquipmentManager.migrateStarterSword(checkpoint.data);",save:'   const checkpoint=TrainingCheckpoint.prepare(saved,raw),data=EquipmentManager.migrateStarterSword(checkpoint.data),progress=data.prologue;\n   let fallback=null;',slots:source['save-slots.js'],hidden:source['hidden-checkpoints.js'],battle:source['battle-checkpoint.js']},source['guard.js'],null,'slots');
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'two-r22-'));let count=0;const eq=(a,b)=>{assert.deepEqual(a,b);count++};const throws=f=>{assert.throws(f);count++};
function store(prefix){let fail=false;const file=k=>path.join(tmp,prefix+encodeURIComponent(k));return {getItem(k){try{return fs.readFileSync(file(k),'utf8')}catch(e){if(e.code==='ENOENT')return null;throw e}},setItem(k,v){if(fail)throw Error('simulated quota');fs.writeFileSync(file(k)+'.tmp',v);fs.renameSync(file(k)+'.tmp',file(k))},removeItem(k){fs.rmSync(file(k),{force:true})},set fail(v){fail=v}}}
try{
 const local=store('local-'),session=store('session-'),window={localStorage:local,sessionStorage:session};new Function('window',source['equipment-data.js'])(window);new Function('window',source['guard.js'])(window);for(const k of ['slots','hidden','battle'])new Function('window',patched[k])(window);
 const {SaveSlots:S,HiddenCheckpoints:H,BattleCheckpoint:B,SaveCatalogGuardCandidate:G,EquipmentData:D}=window;
 const base={version:30,prologue:{version:2,storyStage:15,moss:{map:'fixture',x:2,y:3}},inventory:{gear:{leather_cap:1}},equipment:{v:1,state:{aidan:{weapon:'oath_sword'}}},members:{aidan:{joined:true,level:1,exp:0}},active:['aidan']};const good=JSON.stringify(base),ids=['willow_staff','ash_staff','scout_bow','ash_bow','rune_focus','scholar_focus','guard_hammer_shield','forged_hammer_shield','dance_bells','silver_dance_bells','travel_mantle','rune_robe'];const bad=JSON.stringify({...base,inventory:{gear:Object.fromEntries(ids.map(id=>[id,1]))}});eq(G.inspectRaw(bad,D.items).unknown,[...ids].sort());
 for(let i=1;i<=20;i++){S.save(i,good);const k=S.key(i),old=local.getItem(k);eq(S.payload(i),good);throws(()=>S.save(i,bad,{overwrite:true}));eq(local.getItem(k),old);local.fail=true;throws(()=>S.save(i,good,{overwrite:true}));local.fail=false;eq(local.getItem(k),old);const record=JSON.parse(old);record.payload=bad;local.setItem(k,JSON.stringify(record));const before=local.getItem(k);throws(()=>S.save(i,good,{overwrite:true}));eq(local.getItem(k),before);eq(S.payload(i),bad)}
 const ctx={storyStage:15,mapId:'fixture',x:2,y:3,inBattle:false,transitioning:false,forcedEncounter:false,canEscape:true,canRecover:true,encounterId:'forestBat1',canAvoidEncounter:true};
 for(const k of ['safe','retry']){eq(H.write(k,good,ctx),true);const key=H.key(k),old=local.getItem(key);eq(H.write(k,bad,ctx),false);eq(local.getItem(key),old);local.fail=true;eq(H.write(k,good,ctx),false);local.fail=false;eq(local.getItem(key),old);const record=JSON.parse(old);record.payload=bad;local.setItem(key,JSON.stringify(record));const before=local.getItem(key);eq(H.write(k,good,ctx),false);eq(local.getItem(key),before)}
 eq(B.capture('normal','forestBat1',good),true);const old=session.getItem(B.KEY);eq(B.capture('normal','forestBat1',bad),false);eq(session.getItem(B.KEY),old);session.fail=true;eq(B.capture('normal','forestBat1',good),false);session.fail=false;eq(session.getItem(B.KEY),old);const rec=JSON.parse(old);rec.payload=bad;session.setItem(B.KEY,JSON.stringify(rec));const before=session.getItem(B.KEY);eq(B.capture('normal','forestBat1',good),false);eq(session.getItem(B.KEY),before);
 console.log(JSON.stringify({node:process.version,sourceBlobs:Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,v[2]])),assertions:count,pass:count,storage:'temporary filesystem adapter, simulated quota failure',scope:'R21 exact storage transformations only, synthetic non-storage anchors, no browser or real saves'}));
}finally{fs.rmSync(tmp,{recursive:true,force:true})}
