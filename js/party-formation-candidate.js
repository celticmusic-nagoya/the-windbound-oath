// GAMEPLAY-R06: immutable editor plan and encounter rows; no save writes.
function createPartyFormation(T){
 'use strict';
 const ids=Object.freeze(['aidan','fiona','liam','morwen','dwarf','dancer']),keys=['A','B','C'];
 const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
 const fail=(s)=>{throw RangeError(s)};
 function joined(m){return ids.filter(id=>own(m,id)&&m[id]?.joined===true)}
 function validate(list,m,empty=false){if(!Array.isArray(list)||list.length>(4)||(!empty&&!list.length)||new Set(list).size!==list.length||list.some(id=>!ids.includes(id)||!own(m,id)||m[id]?.joined!==true))fail('party');return [...list]}
 function snapshot(manager,rows={}){
  if(!manager||!manager.members||!rows||typeof rows!=='object'||Array.isArray(rows))fail('manager');
  const m=manager.members,active=validate(manager.active,m),reserve=joined(m).filter(id=>!active.includes(id));
  const squads=Object.fromEntries(keys.map(k=>[k,validate(manager.squads?.[k]??[],m,true)]));
  const formation=T.roster(active,m,rows);
  return Object.freeze({active:Object.freeze(active),reserve:Object.freeze(reserve),squads:Object.freeze(Object.fromEntries(keys.map(k=>[k,Object.freeze(squads[k])]))),formation:Object.freeze(formation),support:manager.support?.id==='lou'&&manager.support.joined===true});
 }
 const fingerprint=s=>JSON.stringify([s.active,s.reserve,s.squads,s.support,s.formation]);
 function edit(manager,rows={}){
  const initial=snapshot(manager,rows),stamp=fingerprint(initial);
  let active=[...initial.active],squads=Object.fromEntries(keys.map(k=>[k,[...initial.squads[k]]])),rowBy=Object.fromEntries(initial.formation.map(x=>[x.id,x.row])),closed=false;
  const open=()=>{if(closed)fail('closed')};
  const m=Object.fromEntries(ids.map(id=>[id,{joined:manager.members[id]?.joined===true}]));
  function view(){return snapshot({members:m,active,squads,support:{id:'lou',joined:initial.support}},rowBy)}
  function setActive(list){open();const next=validate(list,m);for(const [i,id] of next.entries())if(!own(rowBy,id))rowBy[id]=i<2?'front':'back';active=next;return view()}
  function swap(outId,inId){open();const i=active.indexOf(outId);if(i<0||active.includes(inId))fail('swap');return setActive(active.map((id,j)=>j===i?inId:id))}
  function setRow(id,row){open();if(!active.includes(id)||!['front','back'].includes(row))fail('row');rowBy[id]=row;return view()}
  function saveSquad(key){open();if(!keys.includes(key))fail('squad');squads[key]=[...active];return view()}
  function loadSquad(key){open();if(!keys.includes(key))fail('squad');return setActive(squads[key])}
  function prepare(current,phase,currentRows={}){open();if(phase!=='field_menu')fail('locked');if(fingerprint(snapshot(current,currentRows))!==stamp)fail('stale');const v=view();closed=true;return Object.freeze({active:v.active,reserve:v.reserve,squads:v.squads,rows:Object.freeze(Object.fromEntries(v.formation.map(x=>[x.id,x.row])))});}
  function cancel(){open();closed=true;return initial}
  return Object.freeze({view,setActive,swap,setRow,saveSquad,loadSquad,prepare,cancel});
 }
 function encounter({generation,party,enemies}){
  if(typeof generation!=='string'||!generation||!Array.isArray(party)||party.length<1||party.length>4||!Array.isArray(enemies)||enemies.length<1||enemies.length>8)fail('encounter');
  const units=new Map();
  for(const [side,list] of [['party',party],['enemy',enemies]])for(const [i,u] of list.entries()){
   if(typeof u?.id!=='string'||!u.id||units.has(u.id)||side==='party'&&!ids.includes(u.id)||!Number.isFinite(u.hp)||u.hp<0||!['front','back'].includes(u.row??(i<2?'front':'back')))fail('unit');
   units.set(u.id,Object.freeze({id:u.id,side,row:u.row??(i<2?'front':'back'),hp:u.hp}));
  }
  const get=id=>units.get(id);
  const alive=side=>[...units.values()].filter(x=>x.side===side&&x.hp>0);
  function updateHP(id,hp){const u=get(id);if(!u||!Number.isFinite(hp)||hp<0)fail('hp');units.set(id,Object.freeze({...u,hp}));return get(id)}
  function targets(id){const u=get(id);return Object.freeze(!u||u.hp<=0?[]:alive(u.side==='party'?'enemy':'party').map(x=>x.id))}
  function resolve({token,source,target,kind,base}){
   if(token!==generation)return Object.freeze({accepted:false,reason:'stale'});
   const a=get(source),b=get(target);if(!a||!b||a.side===b.side||a.hp<=0||b.hp<=0)return Object.freeze({accepted:false,reason:'target'});
   const factor=T.formationFactor({kind,sourceRow:a.row,targetRow:b.row,frontAlive:alive(b.side).some(x=>x.row==='front')});
   return Object.freeze({accepted:true,factor,damage:T.resolveDamage({base,formation:factor})});
  }
  return Object.freeze({targets,resolve,updateHP,get,units:()=>Object.freeze([...units.values()])});
 }
 return Object.freeze({snapshot,edit,encounter});
}
if(typeof module!=='undefined'&&module.exports)module.exports=createPartyFormation(require('./battle-tactics-candidate.js'));
else if(typeof window!=='undefined')window.PartyFormationCandidate=createPartyFormation(window.BattleTacticsCandidate);
