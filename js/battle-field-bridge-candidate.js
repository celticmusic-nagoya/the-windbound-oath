// GAMEPLAY-R14: detached live-data field bridge, no runtime writes or activation.
function createFieldBridge(P,F,L){
 'use strict';
 const reject=reason=>Object.freeze({accepted:false,reason});
 const statKeys=['maxHp','maxMp','atk','def','mag','spd','cri'];
 const types={mossSlime:'moss_slime',forestBat:'forest_bat',leafyBoar:'leafy_boar',fieldGob:'goblin'};
 function prepare({encounterId,storyStage,partyManager,rows={},charStats,equipment,combat,readContext,enabledSkills=[],costOverrides={},windDance=false,seed=1,itemStock=null}){
  if(!F.enabled(encounterId,storyStage))return reject('legacy_only');
  if(typeof charStats!=='function'||typeof readContext!=='function'||typeof equipment?.attackProfiles!=='function'||!Number.isSafeInteger(combat?.generation)||combat.generation<0)throw RangeError('dependencies');
  const generation=combat.generation,context=readContext();
  if(context?.encounterId!==encounterId||context.storyStage!==storyStage||context.generation!==generation||context.phase!=='field_battle')return reject('context');
  const roster=P.snapshot(partyManager,rows);
  const m=encounterId.match(/^([a-zA-Z]+)([1-3])$/),type=types[m[1]],enemies=combat.enemies?.normal;
  if(!Array.isArray(enemies)||enemies.length!==Number(m[2])||enemies.some((e,i)=>e.id!=='normal_enemy_'+i||e.type!==type||e.hp!==e.maxHp||e.hp<=0))return reject('enemy_roster');
  const units=roster.formation.map(({id,row})=>{
   const s=charStats(id),v=Object.fromEntries(statKeys.map(k=>[k,s[k]??(k==='cri'?5:undefined)]));
   return {id,side:'party',joined:true,level:partyManager.members[id].level,row,...v,hp:v.maxHp,mp:v.maxMp,tp:0,flags:{windDance:id==='fiona'&&windDance===true}};
  });
  const enemyUnits=enemies.map((e,i)=>({id:e.id,side:'enemy',row:i<2?'front':'back',level:1,hp:e.hp,maxHp:e.maxHp,atk:e.atk,def:e.def,spd:e.spd,mag:0,mp:0,maxMp:0,tp:0,cri:0,drain:e.drain??0}));
  const token='field:'+generation+':'+encounterId;
  const lab=L.create({generation:token,units:[...units,...enemyUnits],enabledSkills,costOverrides,attackProfiles:equipment.attackProfiles(roster.active),defenceProfiles:Object.fromEntries(roster.active.map(id=>[id,['aidan','dwarf'].includes(id)?'guard':'evade'])),advancedRules:true,seed,itemStock});
  let issued=false,closed=false;
  function current(){const c=readContext();return c?.generation===generation&&c?.encounterId===encounterId&&c?.storyStage===storyStage&&c?.phase==='field_battle'}
  function run(fn,...args){if(closed||!current()){if(!closed){closed=true;lab.close()}return reject('stale_context')}return fn(...args)}
  function receipt(){
   if(closed||!current()){if(!closed){closed=true;lab.close()}return reject('stale_context')}
   if(issued||!['victory','defeat'].includes(lab.status))return reject('not_terminal_or_issued');
   issued=true;
   return Object.freeze({accepted:true,encounterId,generation,token,outcome:lab.status,rounds:lab.round,...(itemStock!==null?{items:lab.itemReceipt()}:{}),party:Object.freeze(lab.units().filter(x=>x.side==='party').map(x=>Object.freeze({id:x.id,hp:x.hp,mp:x.mp,tp:x.tp}))),enemies:Object.freeze(lab.units().filter(x=>x.side==='enemy').map(x=>Object.freeze({id:x.id,hp:x.hp})))});
  }
  function close(){if(!closed)lab.close();closed=true;}
  return Object.freeze({accepted:true,token,roster,begin:()=>run(lab.begin),commandInfo:id=>run(lab.commandInfo,id),targets:(...a)=>run(lab.targets,...a),choose:(...a)=>run(lab.choose,...a),seal:()=>run(lab.seal),advance:now=>run(lab.advance,now),finish:opts=>run(lab.finish,opts),input:(...a)=>run(lab.input,...a),rhythm:e=>run(lab.rhythm,e),read:lab.read,units:lab.units,itemReceipt:()=>run(lab.itemReceipt),receipt,close,get status(){return closed?'closed':lab.status},get unqueued(){return lab.unqueued}});
 }
 return Object.freeze({prepare});
}
if(typeof module!=='undefined'&&module.exports)module.exports=createFieldBridge(require('./party-formation-candidate.js'),require('./battle-field-stats-candidate.js'),require('./battle-lab-candidate.js'));
else if(typeof window!=='undefined')window.BattleFieldBridgeCandidate=createFieldBridge(window.PartyFormationCandidate,window.BattleFieldStats,window.BattleLabCandidate);
