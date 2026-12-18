'use strict';
function verify(E,L){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const u=(id,side,spd,extra={})=>({id,side,spd,joined:true,level:14,hp:100,maxHp:100,mp:40,maxMp:40,tp:60,atk:20,def:10,mag:20,cri:0,row:'front',...extra});
 const enemy={flags:{enemySkills:['enemy.burst','enemy.frenzy']}};
 const make=(units,extra={})=>E.create({generation:'g',units,advancedRules:true,seed:1,enabledSkills:['dwarf.shieldbash','fiona.winddance','enemy.burst','enemy.frenzy'],costOverrides:{'dwarf.shieldbash':{key:'tp',amount:10}},...extra});
 const sub=(b,id,skillId,target)=>b.submit({token:'g',actorId:id,skillId,target});
 function act(b,id,skill,target){b.begin();eq(sub(b,id,skill,target).accepted,true);b.seal();const a=b.next('g');const r=b.finish(a.actionId,{skip:true});eq(r.accepted,true);eq(b.end().accepted,true);return r}
 let b=make([u('aidan','party',20,{tp:95}),u('e','enemy',10)]);let x=act(b,'aidan','attack','e');eq(b.read('aidan').tp,100);eq(x.events[1].tpGain,5);eq(x.events.length,2);eq(b.read('e').hp,80);act(b,'aidan','guard','aidan');eq(b.read('aidan').tp,100);
 b=make([u('fiona','party',20,{mp:39}),u('e','enemy',10)],{boltMana:true});act(b,'fiona','attack','e');eq(b.read('fiona').mp,40);b=make([u('fiona','party',20,{mp:39}),u('e','enemy',10)]);act(b,'fiona','attack','e');eq(b.read('fiona').mp,39);
 b=make([u('aidan','party',20,{cri:100}),u('e','enemy',10)]);x=act(b,'aidan','attack','e');eq(x.events[0].critical,true);eq(x.events[0].damage,30);
 b=make([u('aidan','party',20),u('e','enemy',10,{hp:50,drain:.6,cri:100})]);x=act(b,'e','attack','aidan');eq(x.events[0].critical,undefined);eq(x.events[0].drained,12);eq(b.read('e').hp,62);eq(b.read('aidan').hp,80);
 b=make([u('aidan','party',20,{hp:4}),u('e','enemy',10,{hp:99,drain:.6})]);x=act(b,'e','attack','aidan');eq(x.events[0].damage,4);eq(x.events[0].drained,1);eq(b.read('e').hp,100);
 b=make([u('aidan','party',20),u('e','enemy',10,{...enemy,maxBreak:10})]);b.begin();sub(b,'aidan','attack','e');sub(b,'e','enemy.frenzy','aidan');b.seal();let a=b.next('g');x=b.finish(a.actionId);eq(b.read('e').broken,true);eq(x.events.find(x=>x.broken).breakLoss,10);eq(b.next('g').reason,'break_skip');eq(b.read('e').break,10);eq(b.read('e').broken,false);eq(b.read('aidan').hp,100);eq(b.end().accepted,true);eq(b.history().filter(x=>x.reason==='break_skip').length,1);
 b=make([u('dwarf','party',20),u('e','enemy',10,{maxBreak:30})]);act(b,'dwarf','dwarf.shieldbash','e');eq(b.read('e').broken,true);b.begin();sub(b,'e','attack','dwarf');b.seal();eq(b.next('g').reason,'break_skip');eq(b.read('e').break,30);b.end();
 b=make([u('aidan','party',20,{atk:0}),u('e','enemy',10,{maxBreak:10})]);act(b,'aidan','attack','e');eq(b.read('e').break,10);
 b=make([u('aidan','party',20),u('e','enemy',10)]);b.begin();eq(sub(b,'e','enemy.frenzy','aidan').reason,'enemy_skill');b.seal();b.end();
 b=make([u('aidan','party',20),u('e','enemy',10,enemy)]);x=act(b,'e','enemy.frenzy','aidan');eq(x.events.map(x=>x.damage),[12,12]);act(b,'e','enemy.burst','aidan');eq(b.multiplier('aidan','atk'),.8);
 b=make([u('fiona','party',20,{flags:{windDance:true}}),u('e','enemy',10)],{seed:0});b.begin();sub(b,'fiona','fiona.winddance');sub(b,'e','attack','fiona');b.seal();a=b.next('g');b.finish(a.actionId);a=b.next('g');x=b.finish(a.actionId);eq(b.read('fiona').hp,80);eq(x.events[0].evaded,undefined);b.end();
 let seed=0;while(((Math.imul(seed,1664525)+1013904223)>>>0)/4294967296>=.15)seed++;
 b=make([u('fiona','party',20,{flags:{windDance:true}}),u('e','enemy',10)],{seed});b.begin();sub(b,'fiona','fiona.winddance');sub(b,'e','attack','fiona');b.seal();a=b.next('g');b.finish(a.actionId);a=b.next('g');x=b.finish(a.actionId);eq(x.events[0].evaded,true);eq(b.read('fiona').hp,100);b.end();
 const lab=L.create({generation:'lab',units:[u('aidan','party',20,{atk:0}),u('e','enemy',10,{...enemy,atk:0})],advancedRules:true});let pattern=[];for(let i=0;i<3;i++){lab.begin();lab.choose('aidan','guard','aidan');lab.seal();for(let j=0;j<3;j++){const a=lab.advance(0);if(!a.accepted)break;if(a.actorId==='e')pattern.push(a.skillId);lab.finish({skip:true})}}eq(pattern,['attack','enemy.burst','enemy.frenzy']);
 return n;
}
console.log('GAMEPLAY-R12 assertions PASS: '+verify(require('../js/battle-effect-candidate.js'),require('../js/battle-lab-candidate.js')));
