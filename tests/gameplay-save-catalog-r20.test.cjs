'use strict';
const fs=require('node:fs'),path=require('node:path'),{execFileSync}=require('node:child_process');
async function verify(src,legacy,patch,guardSource,G){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const fresh=JSON.parse(JSON.stringify(["willow_staff","ash_staff","scout_bow","ash_bow","rune_focus","scholar_focus","guard_hammer_shield","forged_hammer_shield","dance_bells","silver_dance_bells","travel_mantle","rune_robe"]));
 const world=new Function(`let storyStage=15,gold=100000,battleItems={};const PartyManager={members:Object.fromEntries(['aidan','fiona','liam','morwen','dwarf','dancer'].map(id=>[id,{joined:true}]))};const window={dispatchEvent(){},FieldTalk:{flag:()=>true},Quest:{state:()=> 'reported'}};const FieldTalk=window.FieldTalk,Quest=window.Quest,CustomEvent=function(){};
 ${src[2]}\n${src[3]}\n${src[1]}\n${src[4]}\nconst Inventory=window.Inventory;\n${src[5]}\nconst EquipmentManager=window.EquipmentManager;\n${src[0]}\nreturn {w:window,I:Inventory,E:EquipmentManager,S:window.Shop,get gold(){return gold}};`)();
 const {w,S,I}=world;const stores=Object.keys(w.ShopData.shops);
 const stock=()=>stores.flatMap(id=>S.stock(id).map(e=>e.id));
 for(const id of fresh){eq(stock().includes(id),false);const store=stores.find(k=>w.ShopData.shops[k].stock.some(e=>e.id===id));eq(S.buy(store,id).reason,'closed');eq(I.count(id),0)}
 eq(world.gold,100000);w.GameplayCatalogTrial=true;eq(stock().some(id=>fresh.includes(id)),false);w.WINDBOUND_DEV=true;eq(fresh.every(id=>stock().includes(id)),true);
 eq(S.buy('rilde_general','willow_staff').ok,true);w.GameplayCatalogTrial=false;eq(stock().includes('willow_staff'),false);eq(S.buy('rilde_general','potion').ok,true);
 const old={};new Function('window',legacy)(old);
 const f=JSON.parse(src[10]),up=JSON.parse(src[10]);up.inventory.gear.ash_staff=1;up.equipment.state.fiona={weapon:'willow_staff'};
 eq(G.inspect(f,old.EquipmentData.items).ok,true);eq(G.inspect(up,w.EquipmentData.items).ok,true);eq(G.inspect(up,old.EquipmentData.items).unknown,['ash_staff','willow_staff']);eq(G.inspectRaw('{',old.EquipmentData.items).ok,false);eq(G.inspectRaw(null,old.EquipmentData.items).ok,true);
 const out=patch(src[8],src[9],guardSource);
 const a=out.index.indexOf('function saveGrowthData(){'),z=out.index.indexOf('function restoreContinueLegacy(',a),loadA=out.index.indexOf('async function loadGrowthData(){'),loadZ=out.index.indexOf('function eraseGrowthData()',loadA);
 function mocked(catalog,raw){
  return new Function('catalog','raw',`const window={EquipmentData:{items:catalog}};${guardSource}
 const SAVE_KEY='slot',localStorage={getItem:()=>raw,setItem:(k,v)=>raw=v};let calls=0,notes=[];const notice=m=>notes.push(m),$=()=>null,rildeReturnActive=false,forestActive=false,storyStage=15,document={body:{classList:{contains:()=>false}}},LoadCoordinator={canSave:true,mayLoad:()=>true,run:()=>{calls++;return true}},MossForest={canSave:true},Inventory={serialize:()=>({gear:{}})},EquipmentManager={serialize:()=>({v:1,state:{}}),migrateStarterSword:x=>x},Quest={serialize:()=>({})},PrologueProgress={serialize:()=>({}),plan:()=>({stage:15})},PartyManager={members:JSON.parse(raw).members,active:[],reserve:[],squads:{},support:{}},gold=0,battleItems={},TrainingCheckpoint={prepare:d=>({data:d})},MossForestStory={canRestoreFreeRoamMap:()=>true};
 ${out.index.slice(a,z)}
 ${out.index.slice(loadA,loadZ)}
 ${out.save}
 return {save:saveGrowthData,load:loadGrowthData,inspect:window.SaveContinue.inspect,get raw(){return raw},get calls(){return calls},notes};`)(catalog,raw);
 }
 const bytes=JSON.stringify(up),m=mocked(old.EquipmentData.items,bytes);m.save();eq(m.raw,bytes);eq(m.notes.length,1);eq(m.inspect().ok,false);eq(m.inspect().error.includes('未対応の装備'),true);eq(await m.load(),false);eq(m.calls,0);eq(m.raw,bytes);eq(m.notes.length,2);
 const x=mocked(w.EquipmentData.items,JSON.stringify(f));if(!x.inspect().ok)throw Error(x.inspect().error);eq(x.inspect().ok,true);eq(await x.load(),true);eq(x.calls,1);x.save();eq(JSON.parse(x.raw).version,30);eq(x.notes.length,0);
 for(const q of [out.index,out.save])if(!q.includes('SaveCatalogGuardCandidate.assertReadable'))throw Error('missing patch');
 return n;
}
const root=path.join(__dirname,'..'),read=p=>fs.readFileSync(path.join(root,p),'utf8');const paths=["js/shop.js","js/data/shop-data.js","js/data/equipment-data.js","js/data/item-data.js","js/inventory.js","js/equipment.js","tests/equipment-catalog-r10.test.cjs","tests/shop-equipment-r09.test.cjs","index.html","js/save-continue.js","tests/fixtures/issue54-stage15.json"];const src=paths.map(read),legacy=execFileSync('git',['show','6ae52ac473e0c0acb43f7a311b4ee36299a79072:js/data/equipment-data.js'],{cwd:root,encoding:'utf8'});verify(src,legacy,require('../tools/gameplay/save-catalog-r20-patch.cjs'),read('js/save-catalog-guard-candidate.js'),require('../js/save-catalog-guard-candidate.js')).then(n=>console.log('R20 assertions PASS: '+n)).catch(e=>{console.error(e);process.exitCode=1});
