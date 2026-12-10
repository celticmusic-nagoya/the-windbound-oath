'use strict';
const E=require('../js/battle-effect-candidate.js');
function tests(E){
 let n=0;const eq=(a,b)=>{if(typeof a==='number'&&typeof b==='number'?Math.abs(a-b)>1e-9:JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b}));n++};
 const u=(id,side,spd,extra={})=>({id,side,spd,joined:true,level:14,hp:100,maxHp:100,mp:40,maxMp:40,tp:60,atk:20,def:10,mag:20,row:'front',...extra});
 const ids=['dancer.inspire','dancer.windstep','dancer.moonstep','fiona.heal','fiona.forestembrace','morwen.shadowbolt','morwen.runeflare','morwen.abyss','dwarf.taunt','dwarf.cover','dwarf.shieldbash','aidan.parry','aidan.windcut'];
 const costs=Object.fromEntries(ids.filter(x=>x.startsWith('dancer')||x.startsWith('morwen')||x.startsWith('dwarf')).map(x=>[x,{key:'mp',amount:5}]));
 const make=(units)=>E.create({generation:'g',units,enabledSkills:ids,costOverrides:costs});
 const party=[u('dancer','party',20),u('fiona','party',12,{hp:50}),u('morwen','party',15),u('dwarf','party',18),u('e','enemy',5,{hp:500,maxHp:500,maxBreak:60})];
 const submit=(b,id,skillId,target)=>b.submit({token:'g',actorId:id,skillId,target});
 function act(b,id,skill,target){b.begin();eq(submit(b,id,skill,target).accepted,true);b.seal();const a=b.next('g');const r=b.finish(a.actionId,{skip:true});eq(r.accepted,true);eq(b.end().accepted,true);return r}
 let b=make(party);b.begin();eq(submit(b,'dancer','dancer.inspire').accepted,true);eq(submit(b,'fiona','fiona.heal','fiona').accepted,true);eq(b.seal(),['dancer','fiona']);let a=b.next('g',0);eq(b.read('dancer').mp,40);eq(b.finish(a.actionId).reason,'rhythm_pending');eq(b.finish('wrong').reason,'pending');
 for(const at of a.beats)eq(b.rhythmInput({token:a.actionId,actorId:'dancer',action:'rhythm_buff',at}).accepted,true);
 let r=b.finish(a.actionId);eq(r.rhythm.factor,1.5);eq(b.multiplier('fiona','atk'),1.3);eq(b.read('dancer').mp,35);eq(b.finish(a.actionId).reason,'pending');a=b.next('g');b.finish(a.actionId);eq(b.read('fiona').hp,92);eq(b.read('fiona').mp,32);b.end();eq(b.read('fiona').effects[0].turns,2);
 act(b,'dancer','dancer.inspire');eq(b.multiplier('fiona','atk'),1.2);eq(b.read('fiona').effects.length,1);b.begin();b.seal();b.end();b.begin();b.seal();b.end();eq(b.multiplier('fiona','atk'),1);
 b=make(party);act(b,'fiona','fiona.forestembrace');eq(b.read('fiona').hp,60);b.begin();b.seal();b.end();eq(b.read('fiona').hp,70);b.begin();b.seal();b.end();eq(b.read('fiona').hp,80);b.begin();b.seal();b.end();eq(b.read('fiona').hp,80);
 b=make(party);b.begin();eq(submit(b,'morwen','morwen.abyss','e').reason,'resonance');b.seal();b.end();for(let i=0;i<3;i++)act(b,'morwen','morwen.shadowbolt','e');eq(b.read('morwen').resonance,3);act(b,'morwen','morwen.abyss','e');eq(b.read('morwen').resonance,0);eq(b.read('e').hp,300);
 b=make(party);b.begin();submit(b,'dwarf','dwarf.taunt','dwarf');submit(b,'e','attack','fiona');b.seal();a=b.next('g');b.finish(a.actionId);a=b.next('g');r=b.finish(a.actionId);eq(r.events[0].target,'dwarf');eq(b.read('fiona').hp,50);eq(b.read('dwarf').hp,80);b.end();
 b=make(party);b.begin();submit(b,'dwarf','dwarf.cover','fiona');submit(b,'e','attack','fiona');b.seal();a=b.next('g');b.finish(a.actionId);a=b.next('g');eq(b.finish(a.actionId).events[0].target,'dwarf');b.end();
 b=make(party);act(b,'dwarf','dwarf.shieldbash','e');eq(b.read('e').break,30);r=act(b,'dwarf','dwarf.shieldbash','e');eq(b.read('e').break,0);eq(r.events[1].broken,true);r=act(b,'dwarf','dwarf.shieldbash','e');eq(r.events[1].broken,false);
 b=make([u('aidan','party',20),u('e','enemy',5)]);b.begin();submit(b,'aidan','aidan.parry','aidan');submit(b,'e','attack','aidan');b.seal();a=b.next('g');b.finish(a.actionId);a=b.next('g');eq(b.finish(a.actionId).events[0].damage,10);eq(b.read('aidan').effects.length,0);b.end();
 b=make(party);b.begin();submit(b,'dancer','dancer.windstep');b.seal();a=b.next('g');b.close();eq(b.finish(a.actionId,{skip:true}).reason,'pending');eq(b.read('dancer').mp,40);eq(b.phase,'closed');eq(party[0].mp,40);
 const bad=f=>{let yes=false;try{f()}catch{yes=true}eq(yes,true)};
 bad(()=>make([...party,u('aidan','party',10)]));bad(()=>make(party.map(v=>v.id==='e'?{...v,row:'invalid'}:v)));
 bad(()=>E.create({generation:'g',units:party,rhythmProfile:{bpm:0}}));
 const mutable={'dancer.inspire':{key:'mp',amount:5}},trial=E.create({generation:'g',units:party,enabledSkills:['dancer.inspire'],costOverrides:mutable});mutable['dancer.inspire'].amount=40;act(trial,'dancer','dancer.inspire');eq(trial.read('dancer').mp,35);
 b=make(party);act(b,'dancer','dancer.windstep');b.begin();submit(b,'fiona','attack','e');submit(b,'morwen','attack','e');eq(b.seal(),['morwen','fiona']);a=b.next('g');b.finish(a.actionId);a=b.next('g');b.finish(a.actionId);b.end();
 b=make(party);act(b,'dancer','dancer.moonstep');eq(b.multiplier('e','mag'),.8);eq(b.read('e').effects[0].type,'mag_down');
 b=make(party);act(b,'morwen','morwen.shadowbolt','e');act(b,'morwen','morwen.runeflare','e');eq(b.read('morwen').resonance,0);
 b=make([u('aidan','party',20),u('e','enemy',5,{hp:10,maxHp:10})]);b.begin();submit(b,'aidan','attack','e');submit(b,'e','attack','aidan');b.seal();a=b.next('g');eq(b.finish(a.actionId).events[0].damage,10);eq(b.next('g').reason,'actor_or_skill');eq(b.end().accepted,true);
 return n;
}
console.log('GAMEPLAY-R08 assertions PASS: '+tests(E));
