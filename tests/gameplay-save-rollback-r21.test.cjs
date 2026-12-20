'use strict';
const fs=require('node:fs'),path=require('node:path'),{execFileSync}=require('node:child_process');
function verify(src,guardSource,prior,patch){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const main=patch({index:src[5],save:src[6]},guardSource,prior,'single'),owner=patch({index:src[0],save:src[1],slots:src[2],hidden:src[3],battle:src[4]},guardSource,prior,'slots');
 for(const out of [main,owner]){for(const m of out.index.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g))if(m[1].trim()&&!/application\/ld\+json/.test(m[0]))new Function(m[1]);new Function(out.save);eq(out.index.includes('assertReadable(d,window.EquipmentData.items)'),true);eq(out.save.includes('assertReadable(data,window.EquipmentData.items)'),true)}
 const fixture=JSON.parse(src[10]),up=JSON.parse(src[10]);up.inventory.gear.ash_staff=1;up.equipment.state.fiona={weapon:'willow_staff'};
 const good=JSON.stringify(fixture),bad=JSON.stringify(up);
 const mem=()=>{const m=new Map();return {getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)}};
 const local=mem(),session=mem(),window={localStorage:local,sessionStorage:session};new Function('window',src[7])(window);new Function('window',guardSource)(window);
 for(const x of [owner.slots,owner.hidden,owner.battle])new Function('window',x)(window);
 const {SaveSlots:S,HiddenCheckpoints:H,BattleCheckpoint:B}=window;
 const throws=fn=>{try{fn();return false}catch{return true}};
 for(let i=1;i<=20;i++){S.save(i,good);eq(S.payload(i),good);const key=S.key(i),old=local.getItem(key);eq(throws(()=>S.save(i,bad,{overwrite:true})),true);eq(local.getItem(key),old);const record=JSON.parse(old);record.payload=bad;local.setItem(key,JSON.stringify(record));const preserved=local.getItem(key);eq(throws(()=>S.save(i,good,{overwrite:true})),true);eq(local.getItem(key),preserved);eq(S.payload(i),bad)}
 const p=fixture.prologue,ctx={storyStage:p.storyStage,mapId:p.moss.map,x:p.moss.x,y:p.moss.y,inBattle:false,transitioning:false,forcedEncounter:false,canEscape:true,canRecover:true,encounterId:'forestBat1',canAvoidEncounter:true};
 for(const k of ['safe','retry']){eq(H.write(k,good,ctx),true);const key=H.key(k),old=local.getItem(key);eq(H.write(k,bad,ctx),false);eq(local.getItem(key),old);const record=JSON.parse(old);record.payload=bad;local.setItem(key,JSON.stringify(record));const preserved=local.getItem(key);eq(H.write(k,good,ctx),false);eq(local.getItem(key),preserved)}
 eq(B.capture('normal','forestBat1',good),true);const old=session.getItem(B.KEY);eq(B.capture('normal','forestBat1',bad),false);eq(session.getItem(B.KEY),old);const rec=JSON.parse(old);rec.payload=bad;session.setItem(B.KEY,JSON.stringify(rec));const preserved=session.getItem(B.KEY);eq(B.capture('normal','forestBat1',good),false);eq(session.getItem(B.KEY),preserved);
 function inspectWith(out,source,replace){
  return new Function('window','raw','replacement',`const localStorage={getItem:()=>raw},PartyManager={members:JSON.parse(raw).members,maxActive:4},TrainingCheckpoint={prepare:d=>({data:replacement||d})},EquipmentManager={migrateStarterSword:d=>d},MossForestStory={canRestoreFreeRoamMap:()=>true},PrologueProgress={plan:p=>({stage:p.storyStage})};${out.save}\nreturn window.SaveContinue.inspect(${source?'raw':''});`)(window,good,replace);
 }
 for(const [out,explicit] of [[main,false],[owner,true]]){eq(inspectWith(out,explicit,null).ok,true);const x=inspectWith(out,explicit,up);eq(x.ok,false);eq(x.error.includes('未対応の装備'),true)}
 return n;
}
const root=path.join(__dirname,'..'),read=p=>fs.readFileSync(path.join(root,p),'utf8'),git=(ref,p)=>execFileSync('git',['show',ref+':'+p],{cwd:root,encoding:'utf8',maxBuffer:4*1024*1024});const src=[...["index.html","js/save-continue.js","js/save-slots.js","js/hidden-checkpoints.js","js/battle-checkpoint.js"].map(p=>git('47f59be88293e1dae628332727ecf376c1c33ce9',p)),...['index.html','js/save-continue.js','js/data/equipment-data.js'].map(p=>git('6ae52ac473e0c0acb43f7a311b4ee36299a79072',p)),read('js/save-catalog-guard-candidate.js'),read('tools/gameplay/save-catalog-r20-patch.cjs'),read('tests/fixtures/issue54-stage15.json')];console.log('R21 rollback assertions PASS: '+verify(src,src[8],require('../tools/gameplay/save-catalog-r20-patch.cjs'),require('../tools/gameplay/save-rollback-r21-patch.cjs')));
