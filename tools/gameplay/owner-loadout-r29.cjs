'use strict';
const PINS={
  "js/battle-field-loadout-candidate.js": {
    "path": "js/battle-field-loadout-candidate.js",
    "ref": "ea2443aabe39e66f3efc74c0fa37ef094f4140f4",
    "sha": "c94141911bec3db52c41734db5ffa6a967cb1674"
  },
  "js/party-formation-candidate.js": {
    "path": "js/party-formation-candidate.js",
    "ref": "e1c338dd1327ee459e5df467adf2089ff5b1f0ad",
    "sha": "bed770acb2c076c78ebaab717cd443804fcbfc34"
  },
  "js/battle-tactics-candidate.js": {
    "path": "js/battle-tactics-candidate.js",
    "ref": "e1c338dd1327ee459e5df467adf2089ff5b1f0ad",
    "sha": "36a85c6bb3137e1b991e650fd2d89c33d2e649ad"
  },
  "js/save-catalog-guard-candidate.js": {
    "path": "js/save-catalog-guard-candidate.js",
    "ref": "e1c338dd1327ee459e5df467adf2089ff5b1f0ad",
    "sha": "9be7a7e0835adb456358a4efe49e20156367efae"
  },
  "js/data/equipment-data.js": {
    "path": "js/data/equipment-data.js",
    "ref": "e1c338dd1327ee459e5df467adf2089ff5b1f0ad",
    "sha": "96a152192e48f1908645d66caae528acdfa0914f"
  },
  "js/data/item-data.js": {
    "path": "js/data/item-data.js",
    "ref": "e1c338dd1327ee459e5df467adf2089ff5b1f0ad",
    "sha": "3d5fb397992fa1de5b44281810c718969b7c6e02"
  },
  "js/inventory.js": {
    "path": "js/inventory.js",
    "ref": "e1c338dd1327ee459e5df467adf2089ff5b1f0ad",
    "sha": "0e29300f7667d8893dbb0e7d78f26ee2577b19ab"
  },
  "js/equipment.js": {
    "path": "js/equipment.js",
    "ref": "e1c338dd1327ee459e5df467adf2089ff5b1f0ad",
    "sha": "e1d91410aca10c2a0a41d11ff1d7a5016e862982"
  },
  "index.html": {
    "path": "index.html",
    "ref": "fcc6dc6f2759ef806e6e65029e7571eff9e2b415",
    "sha": "205f0af5e238f80cab72eb29164bd089c37eaedf"
  },
  "rollback-catalog": {
    "path": "js/data/equipment-data.js",
    "ref": "6ae52ac473e0c0acb43f7a311b4ee36299a79072",
    "sha": "df15a5a0876eb339fee72b0c30760d6f16715ab9"
  }
};
function verify(files,log=console.log){
 const cache={};function load(p){if(cache[p])return cache[p].exports;const m={exports:{}};cache[p]=m;new Function('module','exports','require',files[p])(m,m.exports,x=>load('js/'+x.replace(/^\.\//,'')));return m.exports}
 const L=load('js/battle-field-loadout-candidate.js');
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const html=files['index.html'],start=html.indexOf('const CHARACTER_DB='),end=html.indexOf('function showBattleResult(',start);if(start<0||end<start)throw Error('anchors');
 const old=new Function('window',files['rollback-catalog']+';return window.EquipmentData.items')({});
 function fixture(){return new Function(`const window={dispatchEvent(){}};const CustomEvent=function(){};let battleItems={potion:4,ether:2};
 ${files['js/data/equipment-data.js']}
 ${files['js/data/item-data.js']}
 ${files['js/inventory.js']}
 ${files['js/equipment.js']}
 const EquipmentManager=window.EquipmentManager;
 ${html.slice(start,end)}
 return {partyManager:PartyManager,charStats,equipment:EquipmentManager,inventory:window.Inventory,catalog:window.EquipmentData.items,stock:battleItems};`)()}
 const prep=(f,rows={},catalog=old,skills=[],costs={})=>L.prepare({...f,rows,rollbackCatalog:catalog,enabledSkills:skills,costOverrides:costs});
 let f=fixture(),rows={aidan:'front',fiona:'back'};
 f.partyManager.members.aidan.level=5;f.partyManager.members.fiona.level=5;
 eq(f.equipment.setStoryWeapon('aidan','oath_sword').ok,true);
 eq(f.inventory.add('leather_armor',1),true);eq(f.equipment.equip('aidan','leather_armor').ok,true);
 eq(f.inventory.add('bronze_ring',1),true);eq(f.equipment.equip('fiona','bronze_ring').ok,true);
 let q=prep(f,rows,old,['fiona.windbloom']);eq(q.accepted,true);eq(q.current(),true);eq(q.snapshot.stats.aidan.atk,30);eq(q.snapshot.stats.aidan.def,24);eq(q.snapshot.stats.fiona.maxHp,126);eq(q.snapshot.profiles.aidan,'attack');eq(q.snapshot.profiles.fiona,null);eq(q.snapshot.stock,{potion:4,ether:2,antidote:0});eq(q.options.rows.fiona,'back');eq(q.options.charStats('aidan').def,24);eq(Object.isFrozen(q.snapshot.stats.aidan),true);
 f.inventory.take('potion');eq(q.current(),false);eq(q.snapshot.stock.potion,4);f.inventory.add('potion');eq(q.current(),false);q=prep(f,rows);eq(q.current(),true);rows.fiona='front';eq(q.current(),false);rows.fiona='back';eq(q.current(),false);q=prep(f,rows);eq(q.current(),true);
 f.partyManager.members.aidan.level++;eq(q.current(),false);f.partyManager.members.aidan.level--;eq(q.current(),false);q=prep(f,rows);eq(q.current(),true);
 eq(f.equipment.unequip('fiona','accessory1').ok,true);eq(q.current(),false);eq(q.snapshot.stats.fiona.maxHp,126);
 f=fixture();f.partyManager.join('liam');f.partyManager.setActive(['liam']);f.partyManager.members.liam.level=5;
 eq(f.inventory.add('scout_bow'),true);eq(prep(f).reason,'rollback_catalog');eq(f.equipment.equip('liam','scout_bow').ok,true);eq(prep(f).reason,'rollback_catalog');
 q=prep(f,{liam:'back'},f.catalog);eq(q.accepted,true);eq(q.snapshot.profiles.liam,'weakshot');eq(q.snapshot.stats.liam.atk,28);eq(q.snapshot.stats.liam.spd,32);eq(q.snapshot.formation[0].row,'back');
 eq(q.options.partyManager.reserve.includes('aidan'),true);eq(q.current(),true);eq(f.inventory.add('ether'),true);eq(q.current(),false);
 f=fixture();f.partyManager.members.aidan.level=0;eq(prep(f).reason,'loadout');
 f=fixture();f.stock.potion=-1;eq(prep(f).reason,'stock');
 f=fixture();eq(prep(f,{aidan:'invalid'}).reason,'loadout');
 log(JSON.stringify({assertions:n}));return {assertions:n};
}
if(require.main===module){const {execFileSync}=require('node:child_process'),assert=require('node:assert/strict');const files={};for(const [key,v] of Object.entries(PINS)){const b=execFileSync('git',['show',v.ref+':'+v.path]);assert.equal(execFileSync('git',['hash-object','--stdin'],{input:b,encoding:'utf8'}).trim(),v.sha,key);files[key]=b.toString('utf8')}verify(files)}
module.exports={verify,PINS};
