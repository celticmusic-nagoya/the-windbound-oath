'use strict';
const {execFileSync}=require('node:child_process');
function verify(sources){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({n,a,b}));n++};const throws=f=>{try{f();return false}catch{return true}};
 const mem=()=>{const x=new Map();return {getItem:k=>x.get(k)??null,setItem:(k,v)=>x.set(k,v),removeItem:k=>x.delete(k)}};
 const localStorage=mem(),sessionStorage=mem(),window={localStorage,sessionStorage};
 new Function("window",sources[4])(window);new Function("window",sources[3])(window);for(const s of sources.slice(0,3))new Function("window",s)(window);
 const {SaveSlots:S,HiddenCheckpoints:H,BattleCheckpoint:B,SaveCatalogGuardCandidate:G,EquipmentData:D}=window;
 const f={version:30,prologue:{version:2,storyStage:15,moss:{map:"forest",x:4,y:5}},members:{aidan:{joined:true}},active:["aidan"],inventory:{gear:{leather_cap:1}},equipment:{v:1,state:{aidan:{weapon:"oath_sword"}}},battleItems:{potion:1}};
 const ids=["willow_staff","ash_staff","scout_bow","ash_bow","rune_focus","scholar_focus","guard_hammer_shield","forged_hammer_shield","dance_bells","silver_dance_bells","travel_mantle","rune_robe"];
 const good=JSON.stringify(f),bad=JSON.stringify({...f,inventory:{gear:Object.fromEntries(ids.map(id=>[id,1]))}}),ctx={storyStage:15,mapId:"forest",x:4,y:5,inBattle:false,transitioning:false,forcedEncounter:false,canEscape:true,canRecover:true,encounterId:"forestBat1",canAvoidEncounter:true};
 eq(G.inspectRaw(bad,D.items).unknown,[...ids].sort());
 for(let i=1;i<=20;i++){S.save(i,good);eq(S.payload(i),good);const k=S.key(i),before=localStorage.getItem(k);eq(throws(()=>S.save(i,bad,{overwrite:true})),true);eq(localStorage.getItem(k),before);const x=JSON.parse(before);x.payload=bad;localStorage.setItem(k,JSON.stringify(x));const old=localStorage.getItem(k);eq(throws(()=>S.save(i,good,{overwrite:true})),true);eq(localStorage.getItem(k),old)}
 for(const k of ["safe","retry"]){eq(H.write(k,good,ctx),true);const key=H.key(k),before=localStorage.getItem(key);eq(H.write(k,bad,ctx),false);eq(localStorage.getItem(key),before);const x=JSON.parse(before);x.payload=bad;localStorage.setItem(key,JSON.stringify(x));const old=localStorage.getItem(key);eq(H.write(k,good,ctx),false);eq(localStorage.getItem(key),old)}
 eq(B.capture("normal","forestBat1",good),true);const before=sessionStorage.getItem(B.KEY);eq(B.capture("normal","forestBat1",bad),false);eq(sessionStorage.getItem(B.KEY),before);const x=JSON.parse(before);x.payload=bad;sessionStorage.setItem(B.KEY,JSON.stringify(x));const old=sessionStorage.getItem(B.KEY);eq(B.capture("normal","forestBat1",good),false);eq(sessionStorage.getItem(B.KEY),old);
 return n;
}
const ref='1a1992c84bae8cd28656cf0e12f5041626738896',main='6ae52ac473e0c0acb43f7a311b4ee36299a79072';const paths=['js/save-slots.js','js/hidden-checkpoints.js','js/battle-checkpoint.js','js/save-catalog-guard-candidate.js','js/data/equipment-data.js'];const src=paths.map((p,i)=>execFileSync('git',['show',(i===4?main:ref)+':'+p],{encoding:'utf8'}));console.log('R24 old catalog assertions PASS: '+verify(src));
