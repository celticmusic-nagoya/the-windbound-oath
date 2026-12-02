// Isolated adapter for the existing LoadCoordinator. No scene loader or SAVE schema.
// load(target,{signal}) returns a uniquely owned lease with synchronous release().
// Shared Three.js resources must be reference-counted by the existing resource owner.
// validate(lease,target) is synchronous. stage(next, previous, target) is
// synchronous, atomic on throw, and returns undo().
export function createAreaTransition({coordinator, load, validate, stage, initial}) {
  for (const fn of [load, validate, stage]) if (typeof fn !== 'function') throw TypeError('adapter callback required');
  for (const key of ['run','mayLoad','current','assertCurrent','onInvalidate']) if(typeof coordinator?.[key] !== 'function') throw TypeError('existing coordinator required');
  const targetOf = (x) => {
    if(!x || typeof x.areaId !== 'string' || !x.areaId.trim() || typeof x.spawnId !== 'string' || !x.spawnId.trim()) throw TypeError('areaId and spawnId required');
    return Object.freeze({areaId:x.areaId,spawnId:x.spawnId});
  };
  function checkLease(x) { if(!x || typeof x.release !== 'function') throw TypeError('owned area lease required'); return x; }
  let active=initial ? {target:targetOf(initial.target),lease:checkLease(initial.lease)} : null;
  let pending=null, cleanupFault=null;
  const released=new WeakSet();
  function release(lease) {
    if(!lease || released.has(lease)) return;
    released.add(lease);
    try { lease.release(); } catch(e) { cleanupFault=e; }
  }
  function rollback(tx) {
    // If undo fails, retain both leases; never dispose a potentially visible scene.
    if(tx.quarantined)return;
    if(tx.undo){try{tx.undo();tx.undo=null;}catch(e){cleanupFault=e;tx.quarantined=true;return;}}
    release(tx.next);tx.next=null;
  }
  async function enter(rawTarget) {
    const target=targetOf(rawTarget);
    if(cleanupFault) return {status:'cleanup-failed',error:cleanupFault};
    if(pending || !coordinator.mayLoad()) return {status:'busy'};
    if(active?.target.areaId===target.areaId && active.target.spawnId===target.spawnId) return {status:'unchanged'};
    const tx={target,prior:active,next:null,undo:null,token:undefined,cancelled:false,controller:new AbortController()};
    pending=tx; let unsubscribe=()=>{};
    const cancel=()=>{tx.cancelled=true;tx.controller.abort();if(!tx.staging){rollback(tx);if(pending===tx)pending=null;}};
    let ok=false, failure;
    try {
      ok=await coordinator.run(async token=>{
        tx.token=token;unsubscribe=coordinator.onInvalidate(cancel);
        const lease=checkLease(await load(target,{signal:tx.controller.signal}));
        // A loader may ignore abort; never attach stale completions.
        if(lease===tx.prior?.lease || lease===active?.lease || (pending!==tx && lease===pending?.next) || released.has(lease)) throw Error('loader returned a non-owned lease');
        tx.next=lease;
        if(tx.cancelled || !coordinator.current(token)){rollback(tx);throw Error('cancelled area load');}
        if(validate(lease,target)!==true) throw Error('area or spawn validation failed');
        coordinator.assertCurrent(token);
        if(tx.cancelled) throw Error('cancelled area load');
        tx.staging=true;let undo;
        try { undo=stage(lease,tx.prior?.lease??null,target); } finally { tx.staging=false; }
        if(typeof undo!=='function') { cleanupFault=Error('stage must return synchronous rollback');tx.quarantined=true;throw cleanupFault; }
        tx.undo=undo;
        if(tx.cancelled || !coordinator.current(token)){rollback(tx);throw Error('cancelled stage');}
      },()=>enter(target));
    } catch(e){failure=e;}
    finally {unsubscribe();}
    if(ok && !tx.cancelled && coordinator.current(tx.token) && tx.next && !cleanupFault){
      active={target,lease:tx.next};tx.next=null;tx.undo=null;release(tx.prior?.lease);
      if(pending===tx)pending=null;
      return cleanupFault?{status:'committed-cleanup-failed',error:cleanupFault}:{status:'committed'};
    }
    // Broken stage contract is quarantined, not disposed blindly.
    rollback(tx);
    if(pending===tx)pending=null;
    if(cleanupFault)return {status:'cleanup-failed',error:cleanupFault};
    return {status:tx.cancelled?'cancelled':'failed',...(failure?{error:failure}:{})};
  }
  return Object.freeze({enter,get active(){return active?.target??null;},get pending(){return !!pending;},get canSave(){return !!active&&!pending&&!cleanupFault&&coordinator.canSave===true;}});
}
