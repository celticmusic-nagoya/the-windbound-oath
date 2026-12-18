// R33 review-only: use existing GameOverPolicy/Screen and TitleScreen. No implicit activation or storage mutation.
function createDefeatPort(){
 'use strict';
 function create({readContext,policy,screen,title,lockBattle}){
  if(typeof readContext!=='function'||typeof policy?.decideDefeat!=='function'||typeof screen?.show!=='function'||typeof title?.returnToTitle!=='function'||typeof lockBattle!=='function')throw TypeError('defeat hooks');
  let highest=-1;
  function dispatch(r){
   const c=readContext();
   if(!r?.accepted||r.outcome!=='defeat'||!Number.isSafeInteger(r.generation)||r.generation<=highest||r.token!=='field:'+r.generation+':'+r.encounterId||c?.owner!=='candidate'||c.phase!=='field_battle'||c.storyStage!==15||c.generation!==r.generation||c.encounterId!==r.encounterId||!Number.isSafeInteger(c.loadGeneration)||c.loadPhase!=='READY'||!Array.isArray(r.party)||!r.party.length||r.party.length>4||new Set(r.party.map(p=>p.id)).size!==r.party.length||policy.decideDefeat({progress:{storyStage:c.storyStage},activeHp:r.party.map(p=>p.hp)})!=='GAME_OVER')return false;
   highest=r.generation;
   const current=()=>{const v=readContext();return v?.owner==='candidate'&&v.phase==='field_battle'&&v.storyStage===15&&v.generation===r.generation&&v.encounterId===r.encounterId&&v.loadGeneration===c.loadGeneration&&v.loadPhase==='READY'};
   // Keep the candidate lease until the actual title reload or a proven owner reset; do not rewind.
   if(lockBattle()!==true||!current()||screen.active)return false;
   let navigating=false;
   function navigate(openLoad){
    if(navigating||!current())return false;
    navigating=true;
    try{const ok=title.returnToTitle({openLoad});if(ok!==true)navigating=false;return ok===true}
    catch(_){navigating=false;return false}
   }
   return screen.show(Object.freeze({onLoad:()=>navigate(true),onTitle:()=>navigate(false)}))===true;
  }
  return Object.freeze({dispatch});
 }
 return Object.freeze({create});
}
const FieldDefeatCandidate=createDefeatPort();
if(typeof module!=='undefined'&&module.exports)module.exports=FieldDefeatCandidate;
else if(typeof window!=='undefined')window.FieldDefeatCandidate=FieldDefeatCandidate;
