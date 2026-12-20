// R27: narrow runtime adapter for the existing R16 lifecycle. No automatic activation.
function createFieldRuntimeHost(L,S,F){
 'use strict';
 const reject=reason=>Object.freeze({accepted:false,reason});
 function create({readState,loadCoordinator,loading,finishAttackBattle,inputPort,enabled=false,itemVictory=null,defeatPort=null}){
  if(typeof readState!=='function'||typeof inputPort?.acquire!=='function'||typeof inputPort?.owns!=='function'||typeof inputPort?.release!=='function')throw TypeError('runtime port');
  let token=null,session=null,claiming=false,quarantined=false,releaseProof=false;
  const context=()=>{
   const s=readState();
   return {owner:token&&s.phase==='field_battle'&&inputPort.owns(token)?'candidate':'legacy',phase:s.phase,generation:s.generation,encounterId:s.phase==='field_battle'?s.encounterId:null,storyStage:s.storyStage};
  };
  const settlement=S.create({readContext:context,finishAttackBattle,itemVictory,defeatPort});
  const life=L.create({readContext:context,loadCoordinator,loading,settlement});
  const ready=s=>enabled===true&&s.phase==='field_battle'&&s.storyStage===15&&F.enabled(s.encounterId,s.storyStage)&&Number.isSafeInteger(s.generation)&&s.entryReady===true&&loadCoordinator.phase==='READY'&&loading.phase==='IDLE';
  function drop(){
   try{if(inputPort.release(token)!==true){quarantined=true;return false}}
   catch(_){quarantined=true;return false}
   token=null;session=null;quarantined=false;releaseProof=false;return true;
  }
  function start(opts){
   if(token||claiming||life.blocksSave)return reject('lease_busy');
   const s=readState();if(!ready(s))return reject('entry_gate');
   claiming=true;
   // The port must exclusively take legacy input BEFORE candidate actions.
   // Contract: false acquire + owns=false guarantees no mutation; release is exact-token and idempotent when already absent.
   token=Object.freeze({generation:s.generation,encounterId:s.encounterId});
   try{
    if(inputPort.acquire(token)!==true){
     // Even a rejected acquisition may have partially changed external input state.
     if(inputPort.owns(token)){quarantined=true;return reject('input_uncertain')}
     token=null;return reject('input_unavailable');
    }
    const now=readState();
    if(!inputPort.owns(token)||!ready(now)||now.generation!==s.generation||now.encounterId!==s.encounterId){
     quarantined=true;return reject('entry_uncertain');
    }
    session=life.start(opts);
    if(!session.accepted){quarantined=true;return reject('entry_uncertain')}
    return session;
   }catch(_){quarantined=true;return reject('entry_uncertain')}
   finally{claiming=false}
  }
  function release(){
   if(!token||claiming)return reject('no_lease');
   const s=readState();
   if(loadCoordinator.phase!=='READY'||loading.phase!=='IDLE'||!['field_menu','title'].includes(s.phase))return reject('reset_not_proven');
   if(life.blocksSave){
    const v=life.release();if(!v.accepted)return v;
    releaseProof=true;
   }else if(!releaseProof&&quarantined&&!(Number.isSafeInteger(s.generation)&&s.generation>token.generation))return reject('reset_not_proven');
   releaseProof=true;
   if(!drop())return reject('input_release_uncertain');
   return Object.freeze({accepted:true,state:'released'});
  }
  return Object.freeze({start,release,get blocksSave(){return claiming||token!==null||life.blocksSave},get state(){return quarantined?'quarantined':life.state}});
 }
 return Object.freeze({create});
}
if(typeof module!=='undefined'&&module.exports)module.exports=createFieldRuntimeHost(require('./battle-field-lifecycle-candidate.js'),require('./battle-field-settlement-candidate.js'),require('./battle-field-stats-candidate.js'));
else if(typeof window!=='undefined')window.FieldRuntimeHostCandidate=createFieldRuntimeHost(window.FieldLifecycleCandidate,window.BattleFieldSettlementCandidate,window.BattleFieldStats);
