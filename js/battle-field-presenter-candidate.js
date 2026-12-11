// R28: UI-neutral presenter port. Existing UI owner supplies the exclusive input port.
function createFieldPresenter(I){
 'use strict';
 const reject=reason=>Object.freeze({accepted:false,reason});
 function create({session,clock,isCurrent}){
  if(!session?.accepted||typeof clock!=='function'||typeof isCurrent!=='function')throw TypeError('presenter dependencies');
  let active=null,commands=null,epoch=0,closed=false,last=-1;
  const current=()=>!closed&&isCurrent()===true;
  const ticket=()=>Object.freeze({sequence:++epoch});
  function now(){const t=clock();if(!Number.isFinite(t)||t<0||t<last)throw RangeError('clock');last=t;return t}
  function call(fn){try{if(!current())return reject('stale');return fn()}catch(_){closed=true;active=null;commands=null;return reject('presenter_uncertain')}}
  function view(){return call(()=>{
   const status=session.status;
   const actors=status==='collect'?session.unqueued.map(id=>Object.freeze({id,commands:session.commandInfo(id)})):[];
   return Object.freeze({accepted:true,status,commandKey:status==='collect'?commands:null,actors:Object.freeze(actors),units:Object.freeze(session.units()),items:typeof session.itemReceipt==='function'?session.itemReceipt():null,action:active?.view??null});
  })}
  function begin(){return call(()=>{const r=session.begin();if(r.accepted)commands=ticket();return r})}
  const commandCurrent=key=>commands!==null&&key===commands&&session.status==='collect';
  function targets(key,actor,skill){return call(()=>commandCurrent(key)?session.targets(actor,skill):reject('stale_command'))}
  function choose(key,actor,skill,target){return call(()=>commandCurrent(key)?session.choose(actor,skill,target):reject('stale_command'))}
  function seal(key){return call(()=>{if(!commandCurrent(key))return reject('stale_command');const r=session.seal();if(r.accepted)commands=null;return r})}
  function advance(){return call(()=>{
   if(active)return reject('action_pending');
   const openedAt=now(),a=session.advance(openedAt);if(!a.accepted)return a;
   const key=ticket();
   const v=Object.freeze({key,actorId:a.actorId,skillId:a.skillId,targets:a.targets,inputActor:a.inputActor,mode:a.inputMode,openedAt,impactAt:a.impactAt,closesAt:a.closesAt,beats:a.beats,guide:a.inputMode==='amplify'?Object.freeze({radius:I.MAGIC.radius,tolerance:I.MAGIC.tolerance}):null});
   active={a,view:v,pointer:null,done:false};return Object.freeze({accepted:true,action:v});
  })}
  function input(key,event={}){
   return call(()=>{
    const x=active;if(!x||x.view.key!==key||x.done)return reject('stale_action');
    const a=x.a,mode=a.inputMode;if(!mode)return reject('no_input');
    if(event.primary===false||event.repeat===true)return reject('repeat_or_secondary');
    const at=now();if(at>a.closesAt)return reject('timeout');
    const e={token:a.actionId,actorId:a.inputActor,action:mode,at,primary:true,repeat:false};
    if(mode==='amplify'){
     const {step,pointerId,x:px,y:py}=event;
     if(!['begin','sample','end'].includes(step)||!Number.isInteger(pointerId)||pointerId<0||!Number.isFinite(px)||!Number.isFinite(py)||px<0||px>1||py<0||py>1)return reject('trace_event');
     if(step==='begin'?x.pointer!==null:x.pointer!==pointerId)return reject('pointer');
     const result=session.input({...e,pointerId,x:px,y:py},step);
     if(result.accepted&&step==='begin')x.pointer=pointerId;
     if(result.accepted&&step==='end')x.done=true;
     return result;
    }
    if(event.step!==undefined&&event.step!=='submit')return reject('event');
    const result=mode==='rhythm_buff'?session.rhythm(e):session.input(e);
    if(result.accepted&&mode!=='rhythm_buff')x.done=true;
    return result;
   });
  }
  function finish(key,{skip=false}={}){
   return call(()=>{
    const x=active;if(!x||x.view.key!==key)return reject('stale_action');
    const result=session.finish({skip:skip===true,at:now()});
    if(result.accepted||result.reason==='invalidated')active=null;
    return result;
   });
  }
  function settle(){return call(()=>{if(active)return reject('action_pending');const r=session.settle();if(['handed_off','defeat_blocked','handoff_uncertain','stale'].includes(r.state))closed=true;return r})}
  function close(){closed=true;active=null;commands=null}
  return Object.freeze({view,begin,targets,choose,seal,advance,input,finish,settle,close});
 }
 return Object.freeze({create});
}
if(typeof module!=='undefined'&&module.exports)module.exports=createFieldPresenter(require('./battle-action-input-candidate.js'));
else if(typeof window!=='undefined')window.FieldPresenterCandidate=createFieldPresenter(window.BattleActionInputCandidate);
