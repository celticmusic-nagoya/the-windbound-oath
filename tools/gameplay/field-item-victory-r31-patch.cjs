// R31 exact R27 index replay; not automatically applied to live source.
function patch(source){
 function replace(a,b){if(source.split(a).length!==2)throw Error('R31 anchor: '+a);source=source.replace(a,b)}
 replace("function finishAttackBattle(){\n if(!PrologueCombat.claimVictory('normal'))return false;","function finishAttackBattle(itemTicket=null){\n if(itemTicket!==null&&(!itemTicket.accepted||itemTicket.state!=='armed'||typeof itemTicket.commit!=='function'))return false;\n if(!PrologueCombat.claimVictory('normal'))return false;");
 replace("     showBattleResult(rw[0]*n,rw[1]*n,()=>{","     const itemResult=itemTicket===null?null:itemTicket.commit(rw[0]*n,rw[1]*n);\n     if(itemTicket!==null&&!itemResult?.accepted)return; // Keep the existing battle/result SAVE lease; owner recovery only.\n     showBattleResult(rw[0]*n,rw[1]*n,()=>{");
 replace("       forestShow();attackBattleBusy=false;\n     });\n     return;\n   }\n   PrologueProgress.defeat(defeated);","       forestShow();attackBattleBusy=false;\n     },itemResult);\n     return;\n   }\n   PrologueProgress.defeat(defeated);");
 replace("function showBattleResult(exp,goldGain,callback){\n const reports=PartyManager.addExp(exp);gold+=goldGain;resultCallback=callback||null;","function showBattleResult(exp,goldGain,callback,itemResult=null){\n if(itemResult!==null&&(itemResult.accepted!==true||itemResult.exp!==exp||itemResult.goldGain!==goldGain||!Array.isArray(itemResult.reports)))throw Error('item result proof');\n const reports=itemResult===null?PartyManager.addExp(exp):itemResult.reports;if(itemResult===null)gold+=goldGain;resultCallback=callback||null;");
 // Only a random field encounter may be dispatched with an item ticket.
 replace(" if(itemTicket!==null&&(!itemTicket.accepted||itemTicket.state!=='armed'||typeof itemTicket.commit!=='function'))return false;"," if(itemTicket!==null&&(!itemTicket.accepted||itemTicket.state!=='armed'||typeof itemTicket.commit!=='function'||storyStage!==15||!/^(mossSlime|forestBat|leafyBoar|fieldGob)[1-3]$/.test(currentGoblin)))return false;");
 return source;
}
module.exports=patch;
