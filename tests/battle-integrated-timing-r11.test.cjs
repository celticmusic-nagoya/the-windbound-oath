'use strict';
function verify(E){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b}));n++};
 const u=(id,side,spd,extra={})=>({id,side,spd,joined:true,level:14,hp:100,maxHp:100,mp:40,maxMp:40,tp:60,atk:20,def:10,mag:20,row:'front',...extra});
 const make=(units,extra={})=>E.create({generation:'g',units,timedActions:true,enabledSkills:['fiona.windbloom','dancer.inspire','aidan.issen','dwarf.cover'],costOverrides:{'dancer.inspire':{key:'mp',amount:8},'dwarf.cover':{key:'mp',amount:5}},...extra});
 const sub=(b,id,skillId,target)=>b.submit({token:'g',actorId:id,skillId,target});
 const tap=(b,a,at=a.impactAt)=>b.actionInput({token:a.actionId,actorId:a.inputActor,action:a.inputMode,at});
 let b=make([u('aidan','party',20),u('e','enemy',10)]);b.begin();sub(b,'aidan','attack','e');b.seal();let a=b.next('g',100);eq(a.inputMode,'attack');eq(b.finish(a.actionId).reason,'input_pending');eq(b.read('e').hp,100);eq(b.actionInput({token:'bad',actorId:'aidan',action:'attack',at:a.impactAt}).accepted,false);eq(tap(b,a).success,true);eq(b.finish(a.actionId).events[0].damage,27);eq(b.finish(a.actionId).accepted,false);eq(b.end().accepted,true);
 b=make([u('liam','party',20,{row:'back'}),u('e','enemy',10)],{attackProfiles:{liam:'weakshot'}});b.begin();sub(b,'liam','attack','e');b.seal();a=b.next('g',0);eq(a.inputMode,'weakshot');tap(b,a);eq(b.finish(a.actionId).events[0].damage,29);b.end();
 b=make([u('fiona','party',20,{row:'back'}),u('e','enemy',10)]);b.begin();sub(b,'fiona','fiona.windbloom','e');b.seal();a=b.next('g');eq(a.inputMode,'amplify');for(let i=0;i<=32;i++)b.actionInput({token:a.actionId,actorId:a.inputActor,action:'amplify',pointerId:1,primary:true,at:i*40,x:.5+.32*Math.cos(i*Math.PI/16),y:.5+.32*Math.sin(i*Math.PI/16)},i===0?'begin':i===32?'end':'sample');eq(b.finish(a.actionId).events[0].damage,52);eq(b.read('fiona').mp,32);b.end();
 for(const [mode,expected] of [['guard',8],['evade',0]]){b=make([u('aidan','party',20),u('e','enemy',10)],{defenceProfiles:{aidan:mode}});b.begin();sub(b,'aidan','guard','aidan');sub(b,'e','attack','aidan');b.seal();a=b.next('g');eq(a.inputMode,null);b.finish(a.actionId);a=b.next('g');eq(a.inputMode,mode);eq(a.inputActor,'aidan');tap(b,a);eq(b.finish(a.actionId).events[0].damage,expected);b.end()}
 b=make([u('dwarf','party',20),u('fiona','party',15),u('e','enemy',10)],{defenceProfiles:{dwarf:'guard',fiona:'evade'}});b.begin();sub(b,'dwarf','dwarf.cover','fiona');sub(b,'e','attack','fiona');b.seal();a=b.next('g');b.finish(a.actionId);a=b.next('g');eq(a.inputActor,'dwarf');eq(a.inputMode,'guard');tap(b,a);eq(b.finish(a.actionId).events[0],{target:'dwarf',damage:8});eq(b.read('fiona').hp,100);b.end();
 b=make([u('dancer','party',20),u('e','enemy',10)]);b.begin();sub(b,'dancer','dancer.inspire');b.seal();a=b.next('g');eq(a.inputMode,'rhythm_buff');for(const at of a.beats)b.rhythmInput({token:a.actionId,actorId:a.actorId,action:'rhythm_buff',at});eq(b.finish(a.actionId).rhythm.factor,1.5);eq(b.read('dancer').mp,32);b.end();
 b=make([u('aidan','party',20),u('e','enemy',10,{def:20})],{statDamage:true});b.begin();sub(b,'aidan','attack','e');b.seal();a=b.next('g');eq(b.finish(a.actionId,{at:a.closesAt}).events[0].damage,10);b.end();
 b=make([u('aidan','party',20),u('e','enemy',10)]);b.begin();sub(b,'aidan','attack','e');b.seal();a=b.next('g');b.close();eq(b.finish(a.actionId,{skip:true}).accepted,false);eq(b.read('e').hp,100);
 return n;
}
console.log('GAMEPLAY-R11 integrated timing assertions PASS: '+verify(require('../js/battle-effect-candidate.js')));
