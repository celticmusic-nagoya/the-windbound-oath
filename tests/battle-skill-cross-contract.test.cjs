'use strict';
function cross(S,R,T,I,P){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b}));n++};
 const u=(id,side,spd)=>({id,side,spd,joined:true,level:14,hp:100,mp:40,tp:30});
 const round=S.createRound({generation:'x',round:1,units:[u('aidan','party',12),u('fiona','party',11),u('dancer','party',17),u('e1','enemy',9)],enabledSkills:['dancer.inspire','fiona.windbloom'],costOverrides:{'dancer.inspire':{key:'mp',amount:8}},attackProfiles:{aidan:'weakshot'}});
 for(const [actorId,skillId,target] of [['dancer','dancer.inspire',undefined],['aidan','attack','e1'],['fiona','fiona.windbloom','e1']])eq(round.submit({token:'x',actorId,skillId,target}).accepted,true);
 eq(round.seal(),['dancer','aidan','fiona']);let a=round.next('x');eq(a.timing,'rhythm_buff');let r=R.create({token:a.actionId,actorId:a.actorId,opensAt:0});for(const at of r.times)r.submit({token:a.actionId,actorId:a.actorId,action:'rhythm_buff',at});eq(Math.round(R.amplifyBuff(.2,r.result)*100),30);eq(round.read('dancer').mp,32);
 a=round.next('x');eq(a.timing,'weakshot');let aim=I.createAim({token:a.actionId,actorId:a.actorId,opensAt:0});eq(aim.submit({token:'old',actorId:a.actorId,action:'weakshot',at:aim.impactAt}).accepted,false);aim.submit({token:a.actionId,actorId:a.actorId,action:'weakshot',at:aim.impactAt});eq(T.resolveDamage({base:100,timing:aim.result}),145);
 a=round.next('x');eq(a.timing,'amplify');const m=I.createMagic({token:a.actionId,actorId:a.actorId,opensAt:0});for(let i=0;i<=32;i++){const e={token:a.actionId,actorId:a.actorId,action:'amplify',pointerId:1,primary:true,at:i*40,x:.5+.32*Math.cos(i*Math.PI/16),y:.5+.32*Math.sin(i*Math.PI/16)};m[i===0?'begin':i===32?'end':'sample'](e)}eq(m.result.success,true);eq(round.read('fiona').mp,32);
 const b=P.encounter({generation:'x',party:[{id:'fiona',hp:100,row:'back'},{id:'aidan',hp:100,row:'front'}],enemies:[{id:'e1',hp:100,row:'back'},{id:'e2',hp:100,row:'front'}]});const f=b.resolve({token:'x',source:'fiona',target:'e1',kind:'magic',base:100});eq(f.factor,1);eq(T.resolveDamage({base:100,formation:f.factor,timing:m.result}),130);eq(round.next('x').reason,'complete');eq(round.read('fiona').mp,32);return n;
}
const mods=[require('../js/battle-skill-contract-candidate.js'),require('../js/battle-rhythm-candidate.js'),require('../js/battle-tactics-candidate.js'),require('../js/battle-action-input-candidate.js'),require('../js/party-formation-candidate.js')];
console.log('GAMEPLAY-R07 cross-contract assertions PASS: '+cross(...mods));
