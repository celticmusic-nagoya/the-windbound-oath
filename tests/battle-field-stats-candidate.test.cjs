'use strict';
const F=require('../js/battle-field-stats-candidate.js');
function tests(F){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b}));n++};const bad=f=>{let x=false;try{f()}catch{ x=true }eq(x,true)};
 const stats={aidan:{maxHp:120,maxMp:12,atk:18,def:13,mag:7},fiona:{maxHp:105,maxMp:36,atk:10,def:10,mag:18}};
 const get=id=>stats[id];
 for(const id of ['mossSlime1','forestBat2','leafyBoar3','fieldGob1']){eq(F.enabled(id,14),false);eq(F.enabled(id,15),true)}
 for(const id of ['attackGob1','attackGob2','forestGob1','northGob1','raider','mossSlime0','fieldGob4','fieldGob10',''])eq(F.enabled(id,15),false);
 const story=F.snapshot('attackGob1',15,()=>{throw Error('must not read')});eq(story.cap('aidan','maxHp'),100);eq(story.cap('fiona','maxHp'),90);eq(story.cap('fiona','maxMp'),30);eq(story.physical('aidan',34),34);eq(story.incoming('fiona',12),12);
 const s=F.snapshot('fieldGob1',15,get);eq(s.active,true);eq(s.cap('aidan','maxHp'),120);eq(s.cap('fiona','maxMp'),36);eq(s.physical('aidan',34),34);eq(s.incoming('aidan',12),12);eq(s.percent('aidan','maxHp',60),50);eq(s.restore('fiona','maxMp',30,12),36);
 stats.aidan={maxHp:131,maxMp:13,atk:25,def:17,mag:8};stats.fiona={maxHp:109,maxMp:40,atk:11,def:12,mag:21};
 eq(s.cap('aidan','maxHp'),120);eq(s.mag('fiona'),18);
 const t=F.snapshot('fieldGob1',15,get);eq(t.cap('aidan','maxHp'),131);eq(t.physical('aidan',34),47);eq(t.physical('aidan',55),76);eq(t.incoming('aidan',12),9);eq(t.mag('fiona'),21);eq(t.cap('fiona','maxMp'),40);eq(t.restore('aidan','maxHp',100,45),131);eq(t.restore('fiona','maxMp',35,12),40);eq(t.percent('aidan','maxHp',131),100);eq(t.percent('aidan','maxHp',150),100);eq(t.physical('aidan',0),0);bad(()=>t.cap('lou','maxHp'));bad(()=>t.cap('aidan','atk'));bad(()=>F.snapshot('fieldGob1',15,()=>({})));bad(()=>t.incoming('aidan',-1));
 return n;
}
console.log('GAMEPLAY-R05 stats assertions PASS: '+tests(F));
