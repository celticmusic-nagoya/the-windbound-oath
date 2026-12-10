// GAMEPLAY-R02: isolated action inputs, provisional values; no runtime activation.
function createBattleActionInput(T){
  'use strict';
  const TAU=2*Math.PI, dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
  const MAGIC=Object.freeze({durationMs:2600,minDurationMs:250,radius:.32,tolerance:.085,minSweep:5.85,maxBacktrack:.55,maxGap:.78,closure:.14,minSamples:12,factor:1.30});
  const AIM=Object.freeze({durationMs:1500,reopenMs:350,windowMs:95,factor:1.45,minRadius:.10});
  function identity(token,actorId){if(typeof token!=='string'||!token||typeof actorId!=='string'||!actorId)throw new TypeError('identity');}
  function number(n,min,max){if(!Number.isFinite(n)||n<min||n>max)throw new RangeError('profile');return n}
  function magicProfile(p){
    const x={...MAGIC,...p};
    number(x.durationMs,500,10000);number(x.minDurationMs,0,x.durationMs);
    number(x.radius,.15,.40);number(x.tolerance,.025,.14);if(x.tolerance>=x.radius||x.radius+x.tolerance>.5)throw new RangeError('circle corridor');
    number(x.minSweep,5.5,TAU);number(x.maxBacktrack,0,.9);number(x.maxGap,.2,1);
    number(x.closure,.04,.22);number(x.minSamples,8,100);number(x.factor,1,3);
    return Object.freeze(x);
  }
  function createMagic({token,actorId,opensAt,profile={}}){
    identity(token,actorId);number(opensAt,0,Number.MAX_SAFE_INTEGER);
    const p=magicProfile(profile),closesAt=opensAt+p.durationMs;
    let result=null,pointer=null,started=false,start=null,last=null,startedAt=0,lastAt=opensAt,count=0,sweep=0,pathAngle=0,invalid=false;
    function reject(reason){return Object.freeze({accepted:false,reason})}
    function finish(success,reason){result=Object.freeze({accepted:true,success,action:'amplify',factor:success?p.factor:1,reason});return result}
    function check(e){
      if(result)return 'consumed';
      if(!e||e.token!==token||e.actorId!==actorId||e.action!=='amplify')return 'identity';
      if(!Number.isFinite(e.at)||e.at<opensAt||e.at<lastAt)return 'time';
      if(e.at>closesAt){finish(false,'timeout');return 'timeout'}
      if(!Number.isInteger(e.pointerId)||e.pointerId<0||e.primary===false)return 'pointer';
      if(!Number.isFinite(e.x)||!Number.isFinite(e.y))return 'coordinates';
      return null;
    }
    function add(e){
      if(++count>1024){invalid=true;return}
      const a={x:e.x,y:e.y};
      if(a.x<0||a.x>1||a.y<0||a.y>1||Math.abs(Math.hypot(a.x-.5,a.y-.5)-p.radius)>p.tolerance)invalid=true;
      if(last){
        const old=Math.atan2(last.y-.5,last.x-.5),next=Math.atan2(a.y-.5,a.x-.5);
        const d=Math.atan2(Math.sin(next-old),Math.cos(next-old));
        if(Math.abs(d)>p.maxGap)invalid=true;
        // Reject shortcuts through the circle as well as off-guide sampled points.
        const mid={x:(a.x+last.x)/2,y:(a.y+last.y)/2};
        if(Math.abs(Math.hypot(mid.x-.5,mid.y-.5)-p.radius)>p.tolerance)invalid=true;
        sweep+=d;pathAngle+=Math.abs(d);
      }else start=a;
      last=a;lastAt=e.at;
    }
    function begin(e){
      const reason=check(e);if(reason)return reject(reason);
      if(started)return reject('already_started');
      started=true;pointer=e.pointerId;startedAt=e.at;add(e);return Object.freeze({accepted:true});
    }
    function sample(e){
      const reason=check(e);if(reason)return reject(reason);
      if(!started||e.pointerId!==pointer)return reject('pointer');
      add(e);return Object.freeze({accepted:true,progress:Math.min(1,Math.abs(sweep)/TAU),valid:!invalid});
    }
    function end(e){
      const r=sample(e);if(!r.accepted)return r;
      const ok=!invalid&&count>=p.minSamples&&e.at-startedAt>=p.minDurationMs&&Math.abs(sweep)>=p.minSweep&&Math.abs(sweep)<=TAU+.45&&pathAngle-Math.abs(sweep)<=p.maxBacktrack&&dist(start,last)<=p.closure;
      return finish(ok,ok?'perfect':'trace_incomplete');
    }
    function expire(at){if(!result&&Number.isFinite(at)&&at>=closesAt)return finish(false,'timeout');return result}
    function cancel(){if(!result)result=Object.freeze({accepted:false,success:false,action:'amplify',factor:1,reason:'cancelled'});return result}
    return Object.freeze({begin,sample,end,expire,cancel,closesAt,profile:p,get result(){return result},get progress(){return Math.min(1,Math.abs(sweep)/TAU)}});
  }
  function createAim({token,actorId,opensAt,profile={}}){
    identity(token,actorId);number(opensAt,0,Number.MAX_SAFE_INTEGER);
    const p=Object.freeze({...AIM,...profile});
    number(p.durationMs,300,5000);number(p.reopenMs,100,2000);number(p.windowMs,20,Math.min(p.durationMs,p.reopenMs));number(p.minRadius,.04,.4);number(p.factor,1,3);
    const impactAt=opensAt+p.durationMs,closesAt=impactAt+p.reopenMs;
    const window=T.createWindow({token,actorId,action:'weakshot',opensAt,impactAt,closesAt,profile:p});
    function radiusAt(at){
      number(at,0,Number.MAX_SAFE_INTEGER);
      const ratio=at<=impactAt?(impactAt-Math.max(opensAt,at))/p.durationMs:Math.min(1,(at-impactAt)/p.reopenMs);
      return p.minRadius+(1-p.minRadius)*ratio;
    }
    function expire(at){if(Number.isFinite(at)&&at>=closesAt&&!window.result)return window.cancel();return window.result}
    return Object.freeze({radiusAt,submit:window.submit,cancel:window.cancel,expire,impactAt,closesAt,profile:p,get result(){return window.result}});
  }
  return Object.freeze({MAGIC,AIM,createMagic,createAim});
}
if (typeof module !== 'undefined' && module.exports) module.exports = createBattleActionInput(require('./battle-tactics-candidate.js'));
else if (typeof window !== 'undefined') window.BattleActionInputCandidate = createBattleActionInput(window.BattleTacticsCandidate);
