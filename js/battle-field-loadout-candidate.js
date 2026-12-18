// R29: immutable encounter loadout derived from current owner APIs. No SAVE or inventory writes.
function createLoadout(P,G){
 'use strict';
 const reject=reason=>Object.freeze({accepted:false,reason});
 const keys=['maxHp','maxMp','atk','def','mag','spd','cri'];
 const canon=x=>Array.isArray(x)?x.map(canon):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canon(x[k])])):x;
 const stamp=x=>JSON.stringify(canon(x));
 function prepare({partyManager,rows={},charStats,equipment,inventory,rollbackCatalog,enabledSkills=[],costOverrides={},windDance=false,enableItems=false}){
  if(typeof charStats!=='function'||typeof equipment?.serialize!=='function'||typeof equipment?.attackProfiles!=='function'||typeof inventory?.serialize!=='function'||typeof inventory?.count!=='function'||!rollbackCatalog)return reject('dependencies');
  function read(){
   const roster=P.snapshot(partyManager,rows),worn=equipment.serialize(),bag=inventory.serialize();
   const compatibility=G.inspect({equipment:worn,inventory:bag},rollbackCatalog);
   if(!compatibility.ok)return reject('rollback_catalog');
   const members=Object.fromEntries(roster.active.map(id=>[id,{joined:true,level:partyManager.members[id].level}]));
   const stats=Object.fromEntries(roster.active.map(id=>{const s=charStats(id);return [id,Object.fromEntries(keys.map(k=>[k,s[k]??(k==='cri'?5:undefined)]))]}));
   const profiles=equipment.attackProfiles(roster.active);
   const stock=Object.fromEntries(['potion','ether','antidote'].map(id=>[id,inventory.count(id)]));
   if(Object.values(stock).some(n=>!Number.isSafeInteger(n)||n<0))return reject('stock');
   if(Object.values(members).some(m=>!Number.isInteger(m.level)||m.level<1||m.level>50)||Object.values(stats).some(s=>keys.some(k=>!Number.isFinite(s[k])||s[k]<(k==='maxHp'?1:0)||s[k]>(k==='cri'?100:100000)))||roster.active.some(id=>!['attack','weakshot',null].includes(profiles[id])))return reject('loadout');
   return {accepted:true,roster,worn,bag,members,stats,profiles,stock};
  }
  try{
   const initial=read();if(!initial.accepted)return initial;
   const fingerprint=stamp(initial),r=initial.roster;
   const snapshot=Object.freeze({active:r.active,formation:r.formation,stats:Object.freeze(Object.fromEntries(Object.entries(initial.stats).map(([id,s])=>[id,Object.freeze({...s})]))),profiles:Object.freeze({...initial.profiles}),stock:Object.freeze({...initial.stock})});
   // Copy every joined member, including reserves/squads, so the existing formation validator accepts the immutable roster.
   const m=Object.freeze(Object.fromEntries([...r.active,...r.reserve].map(id=>[id,Object.freeze({joined:true,level:partyManager.members[id].level})])));
   const options=Object.freeze({partyManager:Object.freeze({members:m,active:r.active,reserve:r.reserve,squads:r.squads,support:Object.freeze({id:'lou',joined:r.support})}),rows:Object.freeze(Object.fromEntries(r.formation.map(v=>[v.id,v.row]))),charStats:id=>snapshot.stats[id],equipment:Object.freeze({attackProfiles:ids=>Object.freeze(Object.fromEntries(ids.map(id=>[id,snapshot.profiles[id]])))}),enabledSkills:Object.freeze([...enabledSkills]),costOverrides:Object.freeze(Object.fromEntries(Object.entries(costOverrides).map(([k,v])=>[k,Object.freeze({...v})]))),windDance:windDance===true,...(enableItems===true?{itemStock:snapshot.stock}:{})});
   let invalidated=false;
   function current(){if(invalidated)return false;try{const v=read();invalidated=!v.accepted||stamp(v)!==fingerprint}catch(_){invalidated=true}return !invalidated}
   return Object.freeze({accepted:true,snapshot,options,current});
  }catch(_){return reject('loadout')}
 }
 return Object.freeze({prepare});
}
if(typeof module!=='undefined'&&module.exports)module.exports=createLoadout(require('./party-formation-candidate.js'),require('./save-catalog-guard-candidate.js'));
else if(typeof window!=='undefined')window.BattleFieldLoadoutCandidate=createLoadout(window.PartyFormationCandidate,window.SaveCatalogGuardCandidate);
