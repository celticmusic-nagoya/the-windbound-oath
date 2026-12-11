'use strict';
const fs=require('node:fs'),path=require('node:path'),{execFileSync}=require('node:child_process');
function verify(src,legacy){
 'use strict';
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const fixture=JSON.parse(src[6]),raw=src[5];
 const saveSource=raw.slice(raw.indexOf('function saveGrowthData(){'),raw.indexOf('function restoreContinueLegacy('));
 const chars=raw.slice(raw.indexOf('const CHARACTER_DB='),raw.indexOf('let gold=0',raw.indexOf('const PartyManager=')));
 function world(parts){
  return new Function(`const window={dispatchEvent(){}};const CustomEvent=function(){};let battleItems={},gold=0,storage=new Map(),notices=[],battle=false;
 const localStorage={getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,v)};const SAVE_KEY='slot';const storyStage=15,forestActive=false,rildeReturnActive=false;
 const document={body:{classList:{contains:k=>k==='battleMode'&&battle}}};const $=()=>null,notice=m=>notices.push(m);const LoadCoordinator={canSave:true},MossForest={canSave:true},Quest={serialize:()=>({})},FieldTalk={serialize:()=>({seen:[],cycle:{},flags:{}})};window.FieldTalk=FieldTalk;
 const TrainingCheckpoint={prepare:(data)=>({data,restoreVillage:false})},MossForestStory={canRestoreFreeRoamMap:()=>true},PrologueProgress={serialize:()=>(${JSON.stringify(fixture.prologue)}),plan:p=>({stage:p.storyStage})};
 ${parts[0]}\n${parts[1]}\n${parts[2]}\nconst Inventory=window.Inventory;\n${parts[3]}\nconst EquipmentManager=window.EquipmentManager;
 ${chars}\n${saveSource}\n${src[4]}
 function apply(d){for(const [id,m] of Object.entries(d.members))PartyManager.members[id]=JSON.parse(JSON.stringify(m));PartyManager.active=[...d.active];PartyManager.reserve=[...d.reserve];PartyManager.squads=JSON.parse(JSON.stringify(d.squads));PartyManager.support={...d.support};gold=d.gold;battleItems={...d.battleItems};Inventory.load(d.inventory);EquipmentManager.load(d.equipment)}
 return {E:EquipmentManager,I:Inventory,P:PartyManager,inspect:window.SaveContinue.inspect,apply,save:saveGrowthData,put:r=>localStorage.setItem('slot',r),get raw(){return localStorage.getItem('slot')},set battle(v){battle=v},notices,get gold(){return gold}};`)();
 }
 let w=world(src),old=world(legacy);const original=JSON.stringify(fixture);w.put(original);eq(w.inspect().ok,true);eq(w.raw,original);w.apply(w.inspect().data);w.save();let d=JSON.parse(w.raw);eq(d.version,30);eq(d.equipment,fixture.equipment);eq(d.inventory,fixture.inventory);eq(d.active,fixture.active);eq(d.prologue,fixture.prologue);
 for(const id of ['liam','morwen','dwarf','dancer'])w.P.join(id);w.P.setActive(['aidan','liam','fiona','dancer']);
 const weapons={fiona:'willow_staff',liam:'scout_bow',morwen:'rune_focus',dwarf:'guard_hammer_shield',dancer:'dance_bells'};
 for(const [id,item] of Object.entries(weapons)){eq(w.I.add(item),true);eq(w.E.equip(id,item).ok,true)}
 const bag=['ash_staff','ash_bow','scholar_focus','forged_hammer_shield','silver_dance_bells','travel_mantle','rune_robe'];
 for(const item of bag)eq(w.I.add(item),true);
 w.save();const upgraded=w.raw,d2=JSON.parse(upgraded);eq(d2.version,30);eq(w.inspect().ok,true);eq(w.raw,upgraded);eq(d2.equipment.state.aidan.weapon,'oath_sword');eq(d2.active,['aidan','liam','fiona','dancer']);eq(d2.equipment.state.liam.weapon,'scout_bow');eq(d2.inventory.gear.ash_staff,1);
 const cold=world(src);cold.put(upgraded);eq(cold.inspect().ok,true);cold.apply(cold.inspect().data);cold.save();eq(JSON.parse(cold.raw).equipment,d2.equipment);eq(JSON.parse(cold.raw).inventory,d2.inventory);eq(JSON.parse(cold.raw).members,d2.members);eq(cold.E.weaponProfile('liam').basicTiming,'weakshot');cold.battle=true;const before=cold.raw;cold.save();eq(cold.raw,before);eq(cold.notices.length,1);
 old.put(upgraded);eq(old.inspect().ok,true);eq(old.raw,upgraded);old.apply(old.inspect().data);eq(old.raw,upgraded);
 const losses={worn:[],bag:[]};for(const [id,item] of Object.entries(weapons)){eq(old.E.get(id).weapon,undefined);losses.worn.push(item)}
 for(const item of bag){eq(old.I.count(item),0);losses.bag.push(item)}
 eq(old.E.get('aidan').weapon,'oath_sword');old.save();const down=JSON.parse(old.raw);eq(down.version,30);eq(Object.keys(down.equipment.state),['aidan']);eq(down.inventory.gear,fixture.inventory.gear);
 const bad=JSON.parse(upgraded);bad.active=['aidan','aidan'];const badRaw=JSON.stringify(bad);cold.put(badRaw);eq(cold.inspect().ok,false);eq(cold.raw,badRaw);
 return {n,losses};
}
const root=path.join(__dirname,'..'),paths=["js/data/equipment-data.js","js/data/item-data.js","js/inventory.js","js/equipment.js","js/save-continue.js","index.html","tests/fixtures/issue54-stage15.json"];
const src=paths.map(p=>fs.readFileSync(path.join(root,p),'utf8'));
const legacy=paths.slice(0,4).map(p=>execFileSync('git',['show','6ae52ac473e0c0acb43f7a311b4ee36299a79072:'+p],{cwd:root,encoding:'utf8',maxBuffer:4*1024*1024}));
const r=verify(src,legacy);console.log('GAMEPLAY-R19 save data assertions PASS: '+r.n);console.log('KNOWN DOWNGRADE LOSS '+JSON.stringify(r.losses));
