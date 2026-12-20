'use strict';
function check(L){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const u=(id,side,spd,ex={})=>({id,side,spd,level:10,joined:true,row:'front',hp:100,maxHp:100,mp:40,maxMp:40,tp:60,atk:20,def:10,mag:20,cri:0,...ex});
 const b=L.create({generation:'g',units:[u('aidan','party',30,{tp:0}),u('fiona','party',25,{mp:7}),u('morwen','party',20),u('e','enemy',10,{maxBreak:10})],enabledSkills:['aidan.issen','fiona.heal','morwen.abyss','morwen.shadowbolt','morwen.runeflare'],costOverrides:{'morwen.abyss':{key:'mp',amount:16},'morwen.runeflare':{key:'mp',amount:10}},advancedRules:true});
 b.begin();const find=(id,s)=>b.commandInfo(id).find(x=>x.id===s);eq(find('aidan','aidan.issen').reason,'resource');eq(find('fiona','fiona.heal').reason,'resource');eq(find('morwen','morwen.abyss').reason,'resonance');eq(find('morwen','morwen.shadowbolt').reason,'cost_unset');eq(find('morwen','morwen.runeflare').available,false);eq(find('aidan','attack').available,true);
 eq(b.choose('aidan','aidan.issen','e').accepted,false);eq(b.choose('aidan','attack','e').accepted,true);eq(b.commandInfo('aidan'),[]);eq(b.choose('fiona','guard','fiona').accepted,true);eq(b.choose('morwen','guard','morwen').accepted,true);b.seal();let a=b.advance(0);eq(a.actorId,'aidan');b.finish({skip:true});for(let i=0;i<3;i++){a=b.advance(0);if(a.accepted)b.finish({skip:true})}eq(b.drainNotices(),[{type:'break_skip',actorId:'e'}]);eq(b.drainNotices(),[]);eq(b.read('e').break,10);eq(b.status,'idle');return n;
}
console.log('GAMEPLAY-R13 command and notice assertions PASS: '+check(require('../js/battle-lab-candidate.js')));
