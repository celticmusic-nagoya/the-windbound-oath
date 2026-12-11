// R15: detached result owner; no runtime activation.
function createFieldSettlement(B,F){
 'use strict';
 const reject=reason=>Object.freeze({accepted:false,reason});
 function create({readContext,finishAttackBattle,itemVictory=null,defeatPort=null}){
  if(typeof readContext!=='function'||typeof finishAttackBattle!=='function')throw TypeError('owner hooks');
  let active=null,highest=-1,history=[];
  const same=(c,s)=>c?.owner==='candidate'&&c.phase==='field_battle'&&c.generation===s.generation&&c.encounterId===s.encounterId&&c.storyStage===s.storyStage;
  function record(s,state,extra={}){s.state=state;const r=Object.freeze({accepted:state==='handed_off',state,generation:s.generation,encounterId:s.encounterId,...extra});history.push(r);return r}
  function start(opts){
   const c=readContext();if(!c||c.owner!=='candidate'||c.phase!=='field_battle'||!F.enabled(c.encounterId,c.storyStage)||!Number.isSafeInteger(c.generation)||c.generation<0)return reject('owner_or_context');
   if(c.generation<=highest)return reject('generation_used');
   if(active&&['running','dispatching','defeat_blocked','handoff_uncertain'].includes(active.state))return reject('unresolved');
   const bridge=B.prepare({...opts,encounterId:c.encounterId,storyStage:c.storyStage,readContext});
   if(!bridge.accepted)return bridge;
   if(bridge.token!=='field:'+c.generation+':'+c.encounterId){bridge.close();return reject('bridge_identity')}
   const s={generation:c.generation,encounterId:c.encounterId,storyStage:c.storyStage,bridge,state:'running'};highest=c.generation;active=s;
   function stale(){if(s.state!=='running')return true;if(same(readContext(),s))return false;bridge.close();record(s,'stale');return true}
   function call(name,...args){if(stale())return reject('not_current');return bridge[name](...args)}
   function settle(){
    if(stale())return reject('not_current');
    const r=bridge.receipt();if(!r.accepted)return r;
    if(r.generation!==s.generation||r.encounterId!==s.encounterId||r.token!==bridge.token){bridge.close();return record(s,'handoff_uncertain',{reason:'receipt_identity'})}
    if(r.outcome==='defeat'){
     bridge.close();
     if(typeof defeatPort?.dispatch!=='function')return record(s,'defeat_blocked',{reason:'owner_policy_pending'});
     s.state='dispatching';
     try{if(!same(readContext(),s)||defeatPort.dispatch(r)!==true)return record(s,'defeat_blocked',{reason:'defeat_dispatch_unconfirmed'});return record(s,'defeat_blocked',{reason:'game_over_shown'})}
     catch(_){return record(s,'defeat_blocked',{reason:'defeat_dispatch_exception'})}
    }
    if(r.outcome!=='victory'||r.enemies.some(e=>e.hp!==0)||!r.party.some(p=>p.hp>0)){bridge.close();return record(s,'handoff_uncertain',{reason:'receipt_invalid'})}
    if(!same(readContext(),s)){bridge.close();return record(s,'stale')}
    // Item ledger is not the live Inventory. Do not award victory before an owner-reviewed atomic inventory handoff.
    if(r.items&&Object.values(r.items.used).some(n=>n>0)){
     if(typeof itemVictory?.prepare!=='function'||typeof itemVictory?.dispatch!=='function'){bridge.close();return record(s,'handoff_uncertain',{reason:'item_commit_pending',items:r.items})}
     s.state='dispatching';
     try{
      const ticket=itemVictory.prepare(r);if(!ticket?.accepted)return record(s,'handoff_uncertain',{reason:'item_prepare',items:r.items});
      s.itemTicket=ticket;
      if(!same(readContext(),s)||itemVictory.dispatch(ticket)!==true){ticket.cancel?.();return record(s,'handoff_uncertain',{reason:'item_dispatch_unconfirmed',items:r.items})}
      return record(s,'handed_off',{outcome:'victory',itemPending:true});
     }catch(error){s.itemTicket?.cancel?.();return record(s,'handoff_uncertain',{reason:'item_dispatch_exception',message:String(error?.message??error).slice(0,200)})}
    }
    s.state='dispatching';
    try{if(finishAttackBattle()!==true)return record(s,'handoff_uncertain',{reason:'legacy_claim_unconfirmed'});return record(s,'handed_off',{outcome:'victory'})}
    catch(error){return record(s,'handoff_uncertain',{reason:'legacy_exception',message:String(error?.message??error).slice(0,200)})}
   }
   function close(){if(s.state!=='running')return reject('not_running');bridge.close();return record(s,'cancelled')}
   return Object.freeze({accepted:true,token:bridge.token,begin:()=>call('begin'),choose:(...a)=>call('choose',...a),seal:()=>call('seal'),advance:n=>call('advance',n),finish:o=>call('finish',o),input:(...a)=>call('input',...a),rhythm:e=>call('rhythm',e),commandInfo:id=>call('commandInfo',id),targets:(...a)=>call('targets',...a),settle,returnReady:()=>!s.itemTicket||s.itemTicket.state==='committed',itemReceipt:()=>call('itemReceipt'),close,read:bridge.read,units:bridge.units,get status(){return s.state==='running'?bridge.status:s.state},get unqueued(){return bridge.unqueued}});
  }
  function releaseAfterOwnerReset(){
   if(!active||!['defeat_blocked','handoff_uncertain','running'].includes(active.state))return reject('not_blocked');
   const c=readContext();if(!Number.isSafeInteger(c?.generation)||c.generation<=active.generation||c.phase==='field_battle')return reject('reset_not_proven');
   active.bridge.close();return record(active,'owner_reset');
  }
  return Object.freeze({start,releaseAfterOwnerReset,history:()=>Object.freeze([...history])});
 }
 return Object.freeze({create});
}
if(typeof module!=='undefined'&&module.exports)module.exports=createFieldSettlement(require('./battle-field-bridge-candidate.js'),require('./battle-field-stats-candidate.js'));
else if(typeof window!=='undefined')window.BattleFieldSettlementCandidate=createFieldSettlement(window.BattleFieldBridgeCandidate,window.BattleFieldStats);
