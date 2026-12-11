// GAMEPLAY-R05: encounter stat snapshot; no save or global state mutation.
function createFieldStats(){
 'use strict';
 const legacy=Object.freeze({aidan:Object.freeze({maxHp:100,maxMp:0,atk:18,def:13,mag:7}),fiona:Object.freeze({maxHp:90,maxMp:30,atk:10,def:10,mag:18})});
 const enabled=(id,stage)=>Number.isInteger(stage)&&stage>=15&&typeof id==='string'&&/^(mossSlime|forestBat|leafyBoar|fieldGob)[1-3]$/.test(id);
 const number=(n,min,max)=>{if(!Number.isFinite(n)||n<min||n>max)throw RangeError('stat');return n};
 const ratio=(v,ref)=>Math.min(4,Math.max(.25,v/ref));
 const scaled=(n,f)=>n===0?0:Math.max(1,Math.round(n*f));
 function snapshot(id,stage,read){
  const active=enabled(id,stage),stats={};
  for(const [actor,b] of Object.entries(legacy)){
   if(!active){stats[actor]=b;continue}
   const s=read(actor),out={};for(const k of ['maxHp','maxMp','atk','def','mag'])out[k]=Math.round(number(s?.[k],k==='maxHp'?1:0,100000));
   stats[actor]=Object.freeze(out);
  }
  const actor=id=>{if(!Object.hasOwn(stats,id))throw RangeError('actor');return stats[id]};
  function cap(id,key){if(!['maxHp','maxMp'].includes(key))throw RangeError('cap');return actor(id)[key]}
  function percent(id,key,value){return Math.min(100,Math.max(0,number(value,0,100000)*100/Math.max(1,cap(id,key))))}
  function physical(id,n){number(n,0,100000);return active?scaled(n,ratio(actor(id).atk,legacy[id].atk)):n}
  function incoming(id,n){number(n,0,100000);return active?scaled(n,ratio(legacy[id].def,Math.max(1,actor(id).def))):n}
  function restore(id,key,current,amount){number(current,0,100000);number(amount,0,100000);return Math.min(cap(id,key),current+amount)}
  return Object.freeze({active,cap,percent,physical,incoming,restore,mag:id=>actor(id).mag});
 }
 return Object.freeze({enabled,snapshot});
}
const BattleFieldStats=createFieldStats();
if(typeof module!=='undefined'&&module.exports)module.exports=BattleFieldStats;
else if(typeof window!=='undefined')window.BattleFieldStats=BattleFieldStats;
