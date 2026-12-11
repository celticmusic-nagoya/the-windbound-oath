'use strict';
const fs=require('node:fs'),path=require('node:path');
function cross(sources,S,F){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b}));n++};
 const E=new Function(`let battleItems={};const window={dispatchEvent(){}};const CustomEvent=function(){};let Inventory;${sources[0]}\n${sources[5]}\n${sources[4]}\nInventory=window.Inventory;\n${sources[2]}\nreturn {E:window.EquipmentManager,I:Inventory};`)();
 const u=(id,side,spd)=>({id,side,spd,joined:true,level:5,hp:100,mp:36,tp:30});
 const units=[u('liam','party',18),u('fiona','party',11),u('e','enemy',9)];
 function action(id,skillId,target,enabledSkills=[]){const r=S.createRound({generation:'g',round:1,units,attackProfiles:E.E.attackProfiles(['liam','fiona']),enabledSkills});eq(r.submit({token:'g',actorId:id,skillId,target}).accepted,true);r.seal();return r.next('g')}
 E.I.add('scout_bow');eq(E.E.equip('liam','scout_bow').ok,true);eq(action('liam','attack','e').timing,'weakshot');
 E.I.add('iron_sword');eq(E.E.equip('liam','iron_sword').ok,true);eq(action('liam','attack','e').timing,'attack');eq(E.I.count('scout_bow'),1);
 E.I.add('willow_staff');eq(E.E.equip('fiona','willow_staff').ok,true);eq(action('fiona','attack','e').timing,null);eq(action('fiona','fiona.windbloom','e',['fiona.windbloom']).timing,'amplify');
 const read=id=>E.E.apply(id,id==='fiona'?{maxHp:105,maxMp:36,atk:10,def:10,mag:18}:{maxHp:120,maxMp:12,atk:18,def:13,mag:7});
 const f=F.snapshot('fieldGob1',15,read);eq(f.cap('fiona','maxMp'),40);eq(f.mag('fiona'),21);eq(F.snapshot('fieldGob1',14,read).cap('fiona','maxMp'),30);
 return n;
}
const sources=["js/data/equipment-data.js","js/data/shop-data.js","js/equipment.js","js/shop.js","js/inventory.js","js/data/item-data.js"].map(p=>fs.readFileSync(path.join(__dirname,'..',p),'utf8'));
console.log('GAMEPLAY-R10 cross-contract assertions PASS: '+cross(sources,require('../js/battle-skill-contract-candidate.js'),require('../js/battle-field-stats-candidate.js')));
