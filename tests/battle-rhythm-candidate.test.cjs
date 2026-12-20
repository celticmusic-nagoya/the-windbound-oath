'use strict';
const R=require('../js/battle-rhythm-candidate.js');
function rhythmTests(R){
 let n=0;const eq=(a,b)=>{if(typeof a==='number'&&typeof b==='number'?Math.abs(a-b)>1e-9:a!==b)throw Error(JSON.stringify({a,b}));n++};const bad=f=>{let b=false;try{f()}catch(e){b=true}eq(b,true)};
 const make=(profile={})=>R.create({token:'g1:serena',actorId:'dancer',opensAt:100,profile});
 const e=(at,extra={})=>({token:'g1:serena',actorId:'dancer',action:'rhythm_buff',at,...extra});
 let s=make();eq(s.times.length,8);eq(s.times[0],1100);eq(s.times[1]-s.times[0],60000/112);
 eq(s.submit(e(1100,{token:'old'})).reason,'identity');eq(s.submit(e(1100,{actorId:'other'})).reason,'identity');eq(s.submit(e(1100,{repeat:true})).reason,'repeat_or_secondary');eq(s.submit(e(1100,{primary:false})).reason,'repeat_or_secondary');
 eq(s.submit(e(100)).reason,'offbeat');eq(s.submit(e(1100)).grade,'perfect');eq(s.submit(e(1100)).reason,'note_consumed');
 for(const t of s.times.slice(1))eq(s.submit(e(t)).grade,'perfect');
 eq(s.result.factor,1.5);eq(s.result.perfect,8);eq(s.result.score,1);eq(s.submit(e(s.times[7])).reason,'consumed');eq(R.amplifyBuff(.2,s.result),.3);eq(R.amplifyBuff(.2,s.result,.25),.25);
 s=make();for(const t of s.times)eq(s.submit(e(t+100)).grade,'good');eq(s.result.factor,1.25);eq(s.result.good,8);
 s=make();eq(s.submit(e(s.times[0]+75)).grade,'perfect');eq(s.submit(e(s.times[1]+150)).grade,'good');eq(s.expire(s.closesAt+1).factor,1.09375);eq(s.result.miss,6);
 s=make();eq(s.expire(s.closesAt),null);eq(s.expire(s.closesAt+1).factor,1);eq(s.result.miss,8);eq(R.amplifyBuff(.2,s.result),.2);
 s=make();s.submit(e(s.times[0]));eq(s.cancel().factor,1);eq(s.result.accepted,false);eq(R.amplifyBuff(.2,s.result),.2);
 s=make();s.submit(e(s.times[0]));eq(s.submit(e(100)).reason,'time');
 s=make({bpm:120,beats:[0,1,2,3],maxFactor:1.4});for(const t of s.times)s.submit(e(t));eq(s.result.factor,1.4);
 bad(()=>make({beats:[0,0]}));bad(()=>make({beats:[0,.1]}));bad(()=>make({bpm:0}));bad(()=>make({perfectMs:151}));bad(()=>make({maxFactor:3}));bad(()=>R.amplifyBuff(.2,null,.1));
 return n;
}
console.log('GAMEPLAY-R03 rhythm assertions PASS: '+rhythmTests(R));
