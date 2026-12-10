'use strict';
const fs=require('node:fs'),path=require('node:path');
function verify(sources){
 let n=0;const same=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b}));n++};
 const x=new Function(`let gold=50000,storyStage=14,battleItems={potion:0,ether:0};const PartyManager={members:Object.fromEntries(['aidan','fiona','liam','morwen','dwarf','dancer'].map(id=>[id,{joined:id==='aidan'||id==='fiona'}]))};const window={WINDBOUND_DEV:true,GameplayCatalogTrial:true,dispatchEvent(){},FieldTalk:{flag:()=>false},Quest:{state:()=>''}};const FieldTalk=window.FieldTalk,Quest=window.Quest,CustomEvent=function(){};let Inventory,EquipmentManager,Shop;
 ${sources[0]}\n${sources[1]}\n${sources[5]}\n${sources[4]}\nInventory=window.Inventory;\n${sources[2]}\nEquipmentManager=window.EquipmentManager;\n${sources[3]}\nShop=window.Shop;return {I:Inventory,E:EquipmentManager,S:Shop,D:window.EquipmentData,M:window.ShopData,join:id=>PartyManager.members[id].joined=true,set stage(n){storyStage=n},get gold(){return gold}};`)();
 const {I,E,S,D,M}=x;const has=(store,id)=>S.stock(store).some(x=>x.id===id);
 same(S.stock('rilde_general').length,0);x.stage=15;same(has('rilde_general','willow_staff'),true);same(has('dunvall_arms','scout_bow'),false);same(has('royal_arms','rune_focus'),false);same(has('royal_arms','guard_hammer_shield'),false);same(has('royal_general','dance_bells'),false);same(S.buy('dunvall_arms','scout_bow').reason,'closed');
 for(const id of ['liam','morwen','dwarf','dancer'])x.join(id);
 const entries=Object.entries(M.shops).flatMap(([s,v])=>v.stock.map(e=>[s,e]));const fresh=entries.filter(([,e])=>D.items[e.id]?.weaponClass||['travel_mantle','rune_robe'].includes(e.id));same(fresh.length,12);
 for(const [s,e] of fresh){same(has(s,e.id),true);same(Number.isSafeInteger(e.price)&&e.price>0,true);const d=D.items[e.id];same(S.buy(s,e.id).ok,true);if(d.equipBy){same(E.equip('aidan',e.id).reason,'not_allowed');same(E.equip(d.equipBy[0],e.id,d.slot).ok,true);same(E.get(d.equipBy[0])[d.slot],e.id);same(S.sell(s,e.id).reason,'not_sellable');same(E.unequip(d.equipBy[0],d.slot).ok,true)}same(S.sell(s,e.id).price,Math.floor(e.price/2))}
 same(E.setStoryWeapon('aidan','oath_sword').ok,true);same(E.weaponProfile('aidan').basicTiming,'attack');same(E.unequip('aidan','weapon').reason,'locked');
 S.buy('dunvall_arms','scout_bow');E.equip('liam','scout_bow');same(E.weaponProfile('liam').basicTiming,'weakshot');same(E.bonus('liam'),{atk:4,spd:2});
 S.buy('royal_arms','guard_hammer_shield');E.equip('dwarf','guard_hammer_shield');same(E.weaponProfile('dwarf').defenceTiming,'guard');same(E.weaponProfile('dwarf').weaponClass,'hammer_shield');
 S.buy('rilde_general','willow_staff');E.equip('fiona','willow_staff');same(E.attackProfiles(['aidan','liam','fiona','dwarf']),{aidan:'attack',liam:'weakshot',fiona:null,dwarf:'attack'});
 const saved=JSON.stringify([I.serialize(),E.serialize()]);const [iv,ev]=JSON.parse(saved);I.load(iv);E.load(ev);same(JSON.stringify([I.serialize(),E.serialize()]),saved);same(E.weaponProfile('liam').basicTiming,'weakshot');
 same(has('royal_arms','steel_sword'),false);same(E.weaponProfile('unknown'),null);same(E.attackProfiles(['morwen','dancer']),{morwen:null,dancer:null});
 return n;
}
const sources=["js/data/equipment-data.js","js/data/shop-data.js","js/equipment.js","js/shop.js","js/inventory.js","js/data/item-data.js"].map(p=>fs.readFileSync(path.join(__dirname,'..',p),'utf8'));
console.log('GAMEPLAY-R10 catalog assertions PASS: '+verify(sources));
