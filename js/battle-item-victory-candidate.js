// R31 review-only: synchronous inventory+growth+gold transaction at the existing delayed result boundary.
// No storage access. Caller must own the exact combat/load generation and prevent concurrent gameplay writes.
function createItemVictory(){
 'use strict';
 const ids=['potion','ether'],reject=reason=>Object.freeze({accepted:false,reason});
 const int=n=>Number.isSafeInteger(n)&&n>=0;
 const stamp=x=>JSON.stringify(x);
 function create({readContext,inventory,partyManager,readBattleItems,readGold,writeGold}){
  if(typeof readContext!=='function'||typeof inventory?.take!=='function'||typeof inventory?.count!=='function'||typeof partyManager?.addExp!=='function'||typeof partyManager?.expToNext!=='function'||typeof readBattleItems!=='function'||typeof readGold!=='function'||typeof writeGold!=='function')throw TypeError('owner hooks');
  let highest=-1;
  function prepare(r){
   try{
    const c=readContext(),match=/^(mossSlime|forestBat|leafyBoar|fieldGob)([1-3])$/.exec(r?.encounterId??'');
    if(!match||r.accepted!==true||r.outcome!=='victory'||!int(r.generation)||r.generation<=highest||r.token!=='field:'+r.generation+':'+r.encounterId||c?.owner!=='candidate'||c.phase!=='field_battle'||c.storyStage!==15||c.generation!==r.generation||c.encounterId!==r.encounterId||!int(c.loadGeneration)||c.loadPhase!=='READY')return reject('identity');
    const same=()=>{const v=readContext();return v?.owner==='candidate'&&v.phase==='field_battle'&&v.storyStage===15&&v.generation===r.generation&&v.encounterId===r.encounterId&&v.loadGeneration===c.loadGeneration&&v.loadPhase==='READY'};
    const items=r.items;
    if(!items||ids.some(id=>!int(items.initial?.[id])||!int(items.remaining?.[id])||!int(items.used?.[id])||items.initial[id]-items.used[id]!==items.remaining[id])||!ids.some(id=>items.used[id]>0)||['initial','remaining','used'].some(k=>Object.keys(items[k]).sort().join(',')!=='ether,potion'))return reject('receipt');
    const initial=Object.freeze({...items.initial}),used=Object.freeze({...items.used}),remaining=Object.freeze({...items.remaining});
    const [expEach,goldEach]={mossSlime:[11,5],forestBat:[15,6],leafyBoar:[14,8],fieldGob:[18,9]}[match[1]],exp=expEach*Number(match[2]),goldGain=goldEach*Number(match[2]);
    const bag=readBattleItems(),members=partyManager.members,gold=readGold();
    const snapshots=Object.entries(members).map(([id,m])=>({id,m,joined:m.joined,level:m.level,exp:m.exp}));
    if(!bag||!int(gold)||!int(gold+goldGain)||snapshots.some(s=>!int(s.exp)||!Number.isInteger(s.level)||s.level<1||s.level>50||typeof s.joined!=='boolean')||ids.some(id=>!int(bag[id]??0)||inventory.count(id)!==initial[id]||(bag[id]??0)!==initial[id]))return reject('baseline');
    const keys=Object.keys(bag),bagBefore=Object.fromEntries(keys.map(k=>[k,bag[k]]));
    if(Object.values(bagBefore).some(n=>!int(n)))return reject('baseline');
    const stableRefs=()=>readBattleItems()===bag&&partyManager.members===members&&Object.keys(members).length===snapshots.length&&snapshots.every(s=>members[s.id]===s.m&&s.m.joined===s.joined);
    const baseline=()=>stableRefs()&&stamp(bag)===stamp(bagBefore)&&readGold()===gold&&snapshots.every(s=>s.m.level===s.level&&s.m.exp===s.exp)&&ids.every(id=>inventory.count(id)===initial[id]);
    const expected=snapshots.map(s=>{let level=s.level,total=s.exp+(s.joined?exp:0);if(!int(total))throw RangeError('exp');if(s.joined)while(level<50){const threshold=partyManager.expToNext(level);if(!int(threshold)||threshold===0)throw RangeError('threshold');if(total<threshold)break;total-=threshold;level++}return {level,exp:total}});
    highest=r.generation;
    let state='armed',failure=null;
    function commit(e,g){
     if(state!=='armed')return reject('consumed');
     state='committing';
     try{
      if(e!==exp||g!==goldGain||!same()||!baseline()){state='rejected';return reject('stale_or_baseline')}
     }catch(_){state='rejected';return reject('stale_or_baseline')}
     try{
      for(const id of ids)if(used[id]>0){if(!same()||!stableRefs()||inventory.take(id,used[id])!==true)throw Error('take')}
      if(!same()||!stableRefs()||ids.some(id=>inventory.count(id)!==remaining[id]))throw Error('stock_postcondition');
      const reports=partyManager.addExp(exp);
      if(!Array.isArray(reports)||!same()||!stableRefs()||snapshots.some((s,i)=>s.m.level!==expected[i].level||s.m.exp!==expected[i].exp))throw Error('growth_postcondition');
      writeGold(gold+goldGain);
      const bagExpected={...bagBefore};for(const id of ids)if(used[id]>0)bagExpected[id]=remaining[id];
      if(!same()||!stableRefs()||stamp(bag)!==stamp(bagExpected)||readGold()!==gold+goldGain||snapshots.some((s,i)=>s.m.level!==expected[i].level||s.m.exp!==expected[i].exp))throw Error('commit_postcondition');
      state='committed';return Object.freeze({accepted:true,reports:Object.freeze(reports),exp,goldGain});
     }catch(error){
      failure=String(error?.message??error).slice(0,160);
      // Never roll an obsolete snapshot into a newer generation or a replaced owner object.
      try{
       if(!same()||!stableRefs()){state='uncertain';return reject('owner_changed')}
       for(const k of Object.keys(bag))if(!Object.hasOwn(bagBefore,k))delete bag[k];
       for(const k of keys)bag[k]=bagBefore[k];
       for(const s of snapshots){s.m.level=s.level;s.m.exp=s.exp}
       writeGold(gold);
       state=baseline()?'rolled_back':'uncertain';
      }catch(_){state='uncertain'}
      return reject(state);
     }
    }
    function cancel(){if(state==='armed')state='cancelled';return state==='cancelled'}
    return Object.freeze({accepted:true,commit,cancel,get state(){return state},get failure(){return failure}});
   }catch(_){return reject('prepare')}
  }
  return Object.freeze({prepare});
 }
 return Object.freeze({create});
}
const BattleItemVictoryCandidate=createItemVictory();
if(typeof module!=='undefined'&&module.exports)module.exports=BattleItemVictoryCandidate;
else if(typeof window!=='undefined')window.BattleItemVictoryCandidate=BattleItemVictoryCandidate;
