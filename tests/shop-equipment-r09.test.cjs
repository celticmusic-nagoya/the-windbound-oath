'use strict';
const fs=require('node:fs'),path=require('node:path');
function verify(sources) {
 let n=0;const same=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b}));n++};
 const runner=new Function('sources',`let gold=2000,storyStage=14,battleItems={potion:0,ether:0};let quest='active';const window={dispatchEvent(){},FieldTalk:{flag:()=>false},Quest:{state:()=>quest}};const FieldTalk=window.FieldTalk,Quest=window.Quest;const CustomEvent=function(){};const document={};let Inventory,EquipmentManager,Shop;
 ${sources[3]}\n${sources[4]}\n${sources[5]}\n${sources[2]}\nInventory=window.Inventory;\n${sources[0]}\nEquipmentManager=window.EquipmentManager;\n${sources[1]}\nShop=window.Shop;return {Inventory,EquipmentManager,Shop,get gold(){return gold},set gold(x){gold=x},set stage(x){storyStage=x},set quest(x){quest=x},get items(){return battleItems}};`);
 const x=runner(sources),I=x.Inventory,E=x.EquipmentManager,S=x.Shop;
 same(S.buy('rilde_general','potion').reason,'closed');same(S.sell('rilde_general','potion').reason,'closed');same(x.gold,2000);x.stage=15;
 same(S.buy('rilde_general','potion',3).ok,true);same(I.count('potion'),3);same(x.gold,1940);same(S.sell('rilde_general','potion',2).price,20);same(I.count('potion'),1);same(x.gold,1960);
 same(S.buy('rilde_general','potion',0).reason,'invalid');same(S.buy('rilde_general','potion',1.5).reason,'invalid');same(S.sell('rilde_general','potion',2).reason,'not_in_bag');same(x.gold,1960);
 I.add('potion',98);same(S.buy('rilde_general','potion').reason,'max');same(I.count('potion'),99);same(S.buy('rilde_general','leather_cap',2).reason,'owned');
 same(S.buy('rilde_general','leather_cap').ok,true);same(E.equip('aidan','leather_cap').ok,true);same(S.buy('rilde_general','leather_cap').reason,'owned');same(S.sell('rilde_general','leather_cap').reason,'not_sellable');same(E.apply('aidan',{maxHp:120,def:13}).def,14);
 I.add('leather_cap',99);same(E.unequip('aidan','head').reason,'max');same(E.get('aidan').head,'leather_cap');same(I.count('leather_cap'),99);
 I.add('knight_helm',1);same(E.equip('aidan','knight_helm').reason,'max');same(I.count('knight_helm'),1);same(E.equip('aidan','leather_cap').ok,true);same(I.count('leather_cap'),99);
 same(S.sell('rilde_general','leather_cap',1).ok,true);same(E.equip('aidan','knight_helm').ok,true);same(I.count('leather_cap'),99);same(E.get('aidan').head,'knight_helm');
 I.add('oath_sword');same(E.equip('aidan','oath_sword').reason,'locked');same(E.setStoryWeapon('aidan','oath_sword').ok,true);same(E.unequip('aidan','weapon').reason,'locked');same(S.sell('royal_arms','oath_sword').reason,'not_sellable');
 I.add('charm_windward');same(S.sell('rilde_general','charm_windward').reason,'not_sellable');same(I.count('charm_windward'),1);same(S.buy('royal_arms','steel_sword').reason,'closed');x.quest='reported';same(S.buy('royal_arms','steel_sword').ok,true);same(E.equip('aidan','steel_sword').reason,'not_allowed');same(E.equip('liam','steel_sword').ok,true);same(E.bonus('liam').atk,9);same(S.sell('royal_arms','steel_sword').reason,'not_sellable');
 I.add('bronze_ring',2);same(E.equip('fiona','bronze_ring').slot,'accessory1');same(E.equip('fiona','bronze_ring').slot,'accessory2');same(E.apply('fiona',{maxHp:105}).maxHp,115);
 const saved=JSON.stringify([I.serialize(),E.serialize()]);const [iv,ev]=JSON.parse(saved);I.load(iv);E.load(ev);same(JSON.stringify([I.serialize(),E.serialize()]),saved);
 same(E.equip('unknown','leather_cap').reason,'not_allowed');same(S.buy('__proto__','potion').reason,'unknown');x.gold=0;same(S.buy('rilde_general','ether').reason,'gold');same(x.gold,0);return n;
}
const sources=["js/equipment.js","js/shop.js","js/inventory.js","js/data/equipment-data.js","js/data/item-data.js","js/data/shop-data.js"].map(p=>fs.readFileSync(path.join(__dirname,'..',p),'utf8'));
console.log('GAMEPLAY-R09 shop/equipment assertions PASS: '+verify(sources));
