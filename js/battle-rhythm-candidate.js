// GAMEPLAY-R03: standalone rhythm-to-buff evaluator; no live activation.
function createRhythmCandidate(){
 'use strict';
 const DEFAULT=Object.freeze({bpm:112,beats:Object.freeze([0,1,2,3,4,5,6,7]),leadMs:1000,perfectMs:75,goodMs:150,maxFactor:1.5});
 const check=(v,min,max)=>{if(!Number.isFinite(v)||v<min||v>max)throw RangeError('profile');return v};
 function create({token,actorId,opensAt,profile={}}){
  if(typeof token!=='string'||!token||typeof actorId!=='string'||!actorId)throw TypeError('identity');
  check(opensAt,0,Number.MAX_SAFE_INTEGER/2);
  const p={...DEFAULT,...profile};
  check(p.bpm,60,180);check(p.leadMs,400,3000);check(p.perfectMs,25,150);check(p.goodMs,p.perfectMs,220);check(p.maxFactor,1,2);
  if(!Array.isArray(p.beats)||p.beats.length<1||p.beats.length>32||p.beats.some((b,i)=>!Number.isFinite(b)||b<0||b>32||i>0&&b<=p.beats[i-1]))throw RangeError('beats');
  const times=Object.freeze(p.beats.map(b=>opensAt+p.leadMs+b*60000/p.bpm));
  if(times.some((t,i)=>i>0&&t-times[i-1]<=2*p.goodMs))throw RangeError('overlapping windows');
  const closesAt=times[times.length-1]+p.goodMs;
  const hits=times.map(()=>null);let result=null,lastAt=opensAt;
  const reject=reason=>Object.freeze({accepted:false,reason});
  function advance(at){for(let i=0;i<times.length;i++)if(hits[i]===null&&at>times[i]+p.goodMs)hits[i]='miss'}
  function finish(reason){
   if(result)return result;
   const perfect=hits.filter(x=>x==='perfect').length,good=hits.filter(x=>x==='good').length,score=(perfect+.5*good)/times.length;
   const cancelled=reason==='cancelled';
   result=Object.freeze({accepted:!cancelled,action:'rhythm_buff',success:!cancelled&&score>0,perfect,good,miss:times.length-perfect-good,score:cancelled?0:score,factor:cancelled?1:1+(p.maxFactor-1)*score,reason});return result;
  }
  function submit(e){
   if(result)return reject('consumed');
   if(!e||e.token!==token||e.actorId!==actorId||e.action!=='rhythm_buff')return reject('identity');
   if(e.repeat===true||e.primary===false)return reject('repeat_or_secondary');
   if(!Number.isFinite(e.at)||e.at<lastAt||e.at<opensAt)return reject('time');
   lastAt=e.at;advance(e.at);if(e.at>closesAt){finish('complete');return reject('timeout')}
   const i=times.findIndex(t=>Math.abs(e.at-t)<=p.goodMs);
   if(i<0)return reject('offbeat');
   if(hits[i]!==null)return reject('note_consumed');
   const errorMs=Math.abs(e.at-times[i]);hits[i]=errorMs<=p.perfectMs?'perfect':'good';
   if(hits.every(x=>x!==null))finish('complete');
   return Object.freeze({accepted:true,note:i,grade:hits[i],errorMs});
  }
  function expire(at){if(result)return result;if(!Number.isFinite(at)||at<lastAt)return null;lastAt=at;advance(at);return at>closesAt?finish('complete'):null}
  function cancel(){return finish('cancelled')}
  return Object.freeze({times,closesAt,submit,expire,cancel,get result(){return result},get grades(){return Object.freeze([...hits])}});
 }
 function amplifyBuff(base,result,cap=1){
  check(base,0,1);check(cap,base,1);
  if(result?.action!=='rhythm_buff'||result.accepted!==true||!result.success)return base;
  return Math.min(cap,base*check(result.factor,1,2));
 }
 return Object.freeze({DEFAULT,create,amplifyBuff});
}
const BattleRhythmCandidate=createRhythmCandidate();
if(typeof module!=='undefined'&&module.exports)module.exports=BattleRhythmCandidate;
else if(typeof window!=='undefined')window.BattleRhythmCandidate=BattleRhythmCandidate;
