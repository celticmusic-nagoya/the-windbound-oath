// R16: owner lease, no live activation or storage access.
function createLifecycle(){
 'use strict';
 const reject=reason=>Object.freeze({accepted:false,reason});
 function create({readContext,loadCoordinator,loading,settlement}){
  if(typeof readContext!=='function'||typeof loadCoordinator?.onInvalidate!=='function'||typeof loadCoordinator?.current!=='function'||typeof settlement?.start!=='function'||!loading)throw TypeError('dependencies');
  let slot=null,disposed=false,highest=-1;
  function invalidate(){
   if(!slot||slot.state==='released')return;
   if(slot.state==='running')slot.session.close();
   slot.state='invalidated';
  }
  const unsubscribe=loadCoordinator.onInvalidate(invalidate);
  function current(s){
   const c=readContext();
   return !disposed&&slot===s&&s.state==='running'&&loadCoordinator.current(s.loadGeneration)&&loadCoordinator.phase==='READY'&&loading.phase==='IDLE'&&c?.owner==='candidate'&&c.phase==='field_battle'&&c.generation===s.generation&&c.encounterId===s.encounterId&&c.storyStage===s.storyStage;
  }
  function start(opts){
   if(disposed||slot&&slot.state!=='released')return reject('lease_busy');
   const c=readContext();
   if(loadCoordinator.phase!=='READY'||loading.phase!=='IDLE'||c?.owner!=='candidate'||c.phase!=='field_battle'||c.storyStage!==15||!Number.isSafeInteger(c.generation)||c.generation<=highest)return reject('entry_gate');
   const loadGeneration=loadCoordinator.generation;
   const session=settlement.start(opts);
   if(!session.accepted)return session;
   const s={session,generation:c.generation,encounterId:c.encounterId,storyStage:c.storyStage,loadGeneration,state:'running'};slot=s;highest=c.generation;
   if(!current(s)){invalidate();return reject('entry_stale')}
   function call(name,...args){if(!current(s)){if(s===slot&&s.state==='running')invalidate();return reject('lease_stale')}return session[name](...args)}
   function settle(){
    if(!current(s)){if(s===slot&&s.state==='running')invalidate();return reject('lease_stale')}
    const r=session.settle();
    if(['handed_off','defeat_blocked','handoff_uncertain','stale'].includes(r.state)){
     if(s.state==='running')s.state=r.state;
    }
    return r;
   }
   return Object.freeze({accepted:true,begin:()=>call('begin'),choose:(...a)=>call('choose',...a),seal:()=>call('seal'),advance:n=>call('advance',n),finish:o=>call('finish',o),input:(...a)=>call('input',...a),rhythm:e=>call('rhythm',e),commandInfo:id=>call('commandInfo',id),targets:(...a)=>call('targets',...a),itemReceipt:()=>call('itemReceipt'),settle,get status(){return s.state==='running'?session.status:s.state},get unqueued(){return s.state==='running'?session.unqueued:[]},units:session.units});
  }
  function release(){
   if(disposed||!slot||slot.state==='released')return reject('no_lease');
   const c=readContext(),s=slot;
   if(loadCoordinator.phase!=='READY'||loading.phase!=='IDLE'||!['field_menu','title'].includes(c?.phase)||c.owner==='candidate'||!Number.isSafeInteger(c.generation))return reject('reset_not_proven');
   // Normal victory returns with same combat/load generation. Ambiguous, cancelled or defeat requires new combat generation.
   if(s.state==='handed_off'){
    if(c.phase!=='field_menu'||c.generation!==s.generation||!loadCoordinator.current(s.loadGeneration)||c.encounterId!==null||s.session.returnReady?.()===false)return reject('return_not_proven');
   }else{
    if(c.generation<=s.generation)return reject('reset_not_proven');
    if(['defeat_blocked','handoff_uncertain','invalidated'].includes(s.state)){
     const r=settlement.releaseAfterOwnerReset();
     if(r.state!=='owner_reset'&&r.reason!=='not_blocked')return reject('settlement_reset');
    }else if(s.state==='running'){s.session.close()}
   }
   s.state='released';return Object.freeze({accepted:true,state:'released'});
  }
  function dispose(){if(disposed)return;invalidate();unsubscribe();disposed=true}
  return Object.freeze({start,release,dispose,get blocksSave(){return Boolean(slot&&slot.state!=='released')},get state(){return slot?.state??'idle'}});
 }
 return Object.freeze({create});
}
const FieldLifecycleCandidate=createLifecycle();
if(typeof module!=='undefined'&&module.exports)module.exports=FieldLifecycleCandidate;
else if(typeof window!=='undefined')window.FieldLifecycleCandidate=FieldLifecycleCandidate;
