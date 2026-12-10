// TWO gameplay R01: isolated provisional rules, no runtime activation or save migration.
function createBattleTactics(){
  'use strict';
  const rows=['front','back'], attacks=['melee','ranged','magic'], actions=['attack','amplify','weakshot','guard','evade'];
  const profiles=Object.freeze({
    attack:Object.freeze({windowMs:110,factor:1.35}),
    amplify:Object.freeze({windowMs:140,factor:1.30}),
    weakshot:Object.freeze({windowMs:95,factor:1.45}),
    guard:Object.freeze({windowMs:125,factor:0.40}),
    evade:Object.freeze({windowMs:90,factor:0})
  });
  const clamp=(n,lo,hi)=>Math.min(hi,Math.max(lo,n));
  const finite=(n,label)=>{if(!Number.isFinite(n))throw new TypeError(label);return n};
  const valid=(n,list,label)=>{if(!list.includes(n))throw new TypeError(label);return n};
  function roster(active,members,requested={}){
    if(!Array.isArray(active)||!members||typeof members!=='object'||!requested||typeof requested!=='object')throw new TypeError('roster');
    if(active.length<1||active.length>4||new Set(active).size!==active.length)throw new RangeError('active size or duplicate');
    return active.map((id,i)=>{
      if(typeof id!=='string'||!Object.prototype.hasOwnProperty.call(members,id)||members[id]?.joined!==true)throw new RangeError('unjoined member');
      const row=Object.prototype.hasOwnProperty.call(requested,id)?valid(requested[id],rows,'row'):(i<2?'front':'back');
      return Object.freeze({id,row});
    });
  }
  function formationFactor({kind,sourceRow,targetRow,frontAlive}){
    valid(kind,attacks,'kind');valid(sourceRow,rows,'source row');valid(targetRow,rows,'target row');
    if(typeof frontAlive!=='boolean')throw new TypeError('frontAlive');
    if(kind!=='melee')return 1;
    return (sourceRow==='back'?.75:1)*(targetRow==='back'&&frontAlive?.65:1);
  }
  function createWindow({token,actorId,action,opensAt,impactAt,closesAt,profile=profiles[action]}){
    if(typeof token!=='string'||!token||typeof actorId!=='string'||!actorId)throw new TypeError('identity');
    valid(action,actions,'action');
    [opensAt,impactAt,closesAt].forEach(n=>finite(n,'time'));
    if(opensAt<0||opensAt>impactAt||impactAt>closesAt)throw new RangeError('time order');
    const w=finite(profile?.windowMs,'window'),f=finite(profile?.factor,'factor');
    if(w<=0||w>1000||(['guard','evade'].includes(action)?f<0||f>1:f<1||f>3))throw new RangeError('profile');
    let result=null;
    function submit(input){
      if(result)return Object.freeze({accepted:false,reason:'consumed'});
      if(!input||input.token!==token||input.actorId!==actorId||input.action!==action)return Object.freeze({accepted:false,reason:'identity'});
      if(!Number.isFinite(input.at)||input.at<opensAt||input.at>closesAt||input.repeat===true)return Object.freeze({accepted:false,reason:'outside_or_repeat'});
      const errorMs=Math.abs(input.at-impactAt),success=errorMs<=w;
      result=Object.freeze({accepted:true,success,errorMs,factor:success?f:1,action});
      return result;
    }
    function cancel(){if(!result)result=Object.freeze({accepted:false,success:false,factor:1,reason:'cancelled',action});return result}
    return Object.freeze({submit,cancel,get result(){return result}});
  }
  function resolveDamage({base,formation=1,timing=null,guard=false}){
    finite(base,'base damage');finite(formation,'formation factor');
    if(base<0||formation<=0||formation>1||typeof guard!=='boolean')throw new RangeError('damage input');
    const action=timing?.action;
    let factor=1;
    if(timing?.accepted===true&&timing.success===true){
      valid(action,actions,'timing action');
      factor=finite(timing.factor,'timing factor');
      if(['guard','evade'].includes(action)?factor<0||factor>1:factor<1||factor>3)throw new RangeError('timing factor');
    }
    // A successful timed defence replaces ordinary guard, never stacks with it.
    const timedDefence=timing?.accepted===true&&timing.success===true&&['guard','evade'].includes(action);
    const value=base*formation*factor*(guard&&!timedDefence?.5:1);
    return value===0?0:Math.max(1,Math.round(value));
  }
  function statScale(base,current,reference){
    [base,current,reference].forEach(n=>finite(n,'stat'));
    if(base<0||current<0||reference<=0)throw new RangeError('stat scale');
    return base===0?0:Math.max(1,Math.round(base*clamp(current/reference,.25,4)));
  }
  return Object.freeze({profiles,roster,formationFactor,createWindow,resolveDamage,statScale});
}
const BattleTacticsCandidate = createBattleTactics();
if (typeof module !== 'undefined' && module.exports) module.exports = BattleTacticsCandidate;
else if (typeof window !== 'undefined') window.BattleTacticsCandidate = BattleTacticsCandidate;
