// R37 review-only after R34. Restore the pre-LOAD durable player model on a failed candidate LOAD.
// Never restore old combat timers, map visuals, navigation, or an obsolete load generation.
// Leave the existing FAILED coordinator and candidate lease intact.
function patch(source){
 function replace(a,b){if(source.split(a).length!==2)throw Error('R37 anchor: '+a);source=source.replace(a,b)}
 replace("async function loadGrowthData(slot=selectedSaveSlot){",`function captureCandidateLoadModel(){
 const clone=x=>JSON.parse(JSON.stringify(x));
 return clone({members:PartyManager.members,active:PartyManager.active,reserve:PartyManager.reserve,squads:PartyManager.squads,support:PartyManager.support,gold,battleItems,inventory:Inventory.serialize(),equipment:EquipmentManager.serialize(),quests:Quest.serialize(),talk:FieldTalk.serialize()});
}
function restoreCandidateLoadModel(before,token,candidate){
 const current=()=>candidate===fieldCandidateHost&&candidate.blocksSave===true&&LoadCoordinator.current(token)&&LoadCoordinator.phase==='FAILED';
 if(!current())return false;
 const clone=x=>JSON.parse(JSON.stringify(x)),replace=(target,value)=>{for(const k of Object.keys(target))delete target[k];Object.assign(target,clone(value))};
 const canonical=x=>Array.isArray(x)?x.map(canonical):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])])):x;
 // The owner APIs are synchronous. Recheck after each group; never write into a new owner.
 if(Object.keys(PartyManager.members).sort().join(',')!==Object.keys(before.members).sort().join(','))return false;
 for(const id of Object.keys(before.members)){if(!current())return false;replace(PartyManager.members[id],before.members[id])}
 PartyManager.active=clone(before.active);PartyManager.reserve=clone(before.reserve);PartyManager.squads=clone(before.squads);replace(PartyManager.support,before.support);
 if(!current())return false;
 gold=before.gold;replace(battleItems,before.battleItems);
 Inventory.load(clone(before.inventory));if(!current())return false;
 EquipmentManager.load(clone(before.equipment));if(!current())return false;
 // Equipment.load may return disallowed gear into the bag. The exact pre-LOAD bag is authoritative.
 Inventory.load(clone(before.inventory));if(!current())return false;
 Quest.load(clone(before.quests));if(!current())return false;
 FieldTalk.load(clone(before.talk));if(!current())return false;
 return JSON.stringify(canonical(captureCandidateLoadModel()))===JSON.stringify(canonical(before));
}
async function loadGrowthData(slot=selectedSaveSlot){`);
 replace("  let restoredToken=null;\n  const ok=await LoadCoordinator.run(async token=>{\n  restoredToken=token;","  let restoredToken=null,previousModel=null;\n  const ok=await LoadCoordinator.run(async token=>{\n  restoredToken=token;\n  if(candidate&&candidate===fieldCandidateHost)previousModel=captureCandidateLoadModel();");
 replace("  if(!ok)return false;\n  if(candidate){","  if(!ok){\n   if(previousModel&&candidate===fieldCandidateHost&&LoadCoordinator.current(restoredToken)&&LoadCoordinator.phase==='FAILED'){\n    let restored=false;try{restored=restoreCandidateLoadModel(previousModel,restoredToken,candidate)}catch(_){}\n    notice(restored?'復帰に失敗しました。所持品と成長記録は復元しました。再試行してください。':'復帰に失敗しました。保存は保護されています。再試行してください。');\n   }\n   return false;\n  }\n  if(candidate){");
 return source;
}
module.exports=patch;
