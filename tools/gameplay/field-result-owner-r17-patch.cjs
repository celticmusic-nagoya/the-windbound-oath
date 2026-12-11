'use strict';
function patchResultOwner(source){
 'use strict';
 const edit=(a,b)=>{if(source.split(a).length!==2)throw Error('anchor '+a);source=source.replace(a,b)};
 edit("let gold=0,resultCallback=null;","let gold=0,resultCallback=null,resultOwner=null;\nfunction clearBattleResultOwner(){resultOwner=null;resultCallback=null;$('#battleResult').style.display='none';}");
 edit(" const reports=PartyManager.addExp(exp);gold+=goldGain;resultCallback=callback||null;"," const reports=PartyManager.addExp(exp);gold+=goldGain;resultCallback=callback||null;\n const owner=Object.freeze({combat:window.PrologueCombat?.generation,load:window.LoadCoordinator?.generation});resultOwner=owner;\n $('#resultContinue').onclick=()=>consumeBattleResult(owner);");
 const a=source.indexOf("$('#resultContinue').onclick=()=>{\n"),z=source.indexOf("\nlet forestGobWins=",a);if(a<0||z<0)throw Error('result anchors');
 source=source.slice(0,a)+`function consumeBattleResult(owner){
 if(!owner||owner!==resultOwner)return false;
 if(owner.combat!==window.PrologueCombat?.generation||owner.load!==window.LoadCoordinator?.generation){clearBattleResultOwner();return false}
 const cb=resultCallback;clearBattleResultOwner();
 // Release only the actor state owned by this result before invoking a callback that may start another battle.
 BattleActorState.end('normal');BattleActorState.end('raider');BattleActorState.end('normal','fiona');BattleActorState.end('normal','tainted_goblin');BattleActorState.end('raider','fiona');BattleActorState.end('raider','lou');BattleActorState.end('raider','goblin_raider');
 if(cb)cb();return true;
}
$('#resultContinue').onclick=()=>false;
`+source.slice(z);
 edit(" window.BattleLoading?.cancel();window.TrainingCheckpoint?.cancel();window.MossForest?.cancelPendingEnter();"," clearBattleResultOwner();\n window.BattleLoading?.cancel();window.TrainingCheckpoint?.cancel();window.MossForest?.cancelPendingEnter();");
 return source;
}
module.exports=patchResultOwner;
