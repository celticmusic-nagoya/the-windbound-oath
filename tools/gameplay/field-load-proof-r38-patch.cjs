// R38: opt-in candidate LOAD only. Match existing cold restore position proof.
// No new map fallback, legacy default, checkpoint, or scene rewind policy.
function patch(source){
 const a="  await applyGrowthData(d,route,checkpoint,token);\n  LoadCoordinator.assertCurrent(token);";
 if(source.split(a).length!==2)throw Error('R38 anchor');
 return source.replace(a,a+"\n  if(candidate&&candidate===fieldCandidateHost&&route?.kind==='FIELD_MAP'){\n   const m=d.prologue?.moss;\n   if(!MossForest.active||!MossForest.canSave||MossForest.entering||MossForest.recoveryRequired||MossForest.busy)throw Error('Field recovery not ready');\n   if(m?.map&&(!Number.isFinite(m.x)||!Number.isFinite(m.y)||MossForest.mapId!==m.map||!Number.isFinite(MossForest.feet?.x)||!Number.isFinite(MossForest.feet?.y)||Math.abs(MossForest.feet.x-(m.x+17))>1||Math.abs(MossForest.feet.y-(m.y+42))>1))throw Error('Saved field position not restored');\n  }");
}
module.exports=patch;
