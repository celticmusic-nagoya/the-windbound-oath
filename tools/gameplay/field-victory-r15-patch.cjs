'use strict';
function patchVictorySource(source){
 'use strict';
 const start=source.indexOf('function finishAttackBattle(){'),end=source.indexOf("\n$('#attackFiona').onclick=",start);
 if(start<0||end<0)throw Error('victory anchors');
 let body=source.slice(start,end);
 const edit=(a,b)=>{if(body.split(a).length!==2)throw Error('anchor mismatch '+a);body=body.replace(a,b)};
 edit("if(!PrologueCombat.claimVictory('normal'))return;","if(!PrologueCombat.claimVictory('normal'))return false;");
 edit("showBattleResult(rw[0]*n,rw[1]*n,()=>{","showBattleResult(rw[0]*n,rw[1]*n,()=>{\n       if(completion!==PrologueCombat.generation||currentGoblin!==defeated)return;");
 edit(" },VICTORY_POSE_MS);\n}"," },VICTORY_POSE_MS);\n return true;\n}");
 return source.slice(0,start)+body+source.slice(end);
}
module.exports=patchVictorySource;
