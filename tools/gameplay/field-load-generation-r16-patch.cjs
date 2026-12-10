'use strict';
function patchLoadGeneration(source){
 'use strict';
 const start=source.indexOf('function finishAttackBattle(){'),end=source.indexOf("\n$('#attackFiona').onclick=",start);
 if(start<0||end<0)throw Error('anchors');
 let body=source.slice(start,end);
 const edit=(a,b)=>{if(body.split(a).length!==2)throw Error('anchor '+a);body=body.replace(a,b)};
 edit("const completion=PrologueCombat.generation;","const completion=PrologueCombat.generation;\n const completionLoad=window.LoadCoordinator?.generation;");
 edit("if(completion!==PrologueCombat.generation)return;","if(completion!==PrologueCombat.generation||completionLoad!==window.LoadCoordinator?.generation)return;");
 edit("if(completion!==PrologueCombat.generation||currentGoblin!==defeated)return;","if(completion!==PrologueCombat.generation||completionLoad!==window.LoadCoordinator?.generation||currentGoblin!==defeated)return;");
 return source.slice(0,start)+body+source.slice(end);
}
module.exports=patchLoadGeneration;
