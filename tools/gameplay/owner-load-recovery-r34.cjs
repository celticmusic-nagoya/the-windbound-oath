'use strict';
const PINS={
  "index.html": {
    "path": "index.html",
    "ref": "fcc6dc6f2759ef806e6e65029e7571eff9e2b415",
    "sha": "205f0af5e238f80cab72eb29164bd089c37eaedf"
  },
  "js/load-coordinator.js": {
    "path": "js/load-coordinator.js",
    "ref": "fcc6dc6f2759ef806e6e65029e7571eff9e2b415",
    "sha": "68d9ee32857cb0ad5c7fb4059a3addb904b16aa9"
  },
  "js/save-continue.js": {
    "path": "js/save-continue.js",
    "ref": "fcc6dc6f2759ef806e6e65029e7571eff9e2b415",
    "sha": "32f85386199900ea4f2887d344b3cd47fbfc4c8f"
  },
  "js/save-slots.js": {
    "path": "js/save-slots.js",
    "ref": "fcc6dc6f2759ef806e6e65029e7571eff9e2b415",
    "sha": "2a2068df083501db94411e4b20244d00833c9814"
  },
  "tools/gameplay/field-item-victory-r31-patch.cjs": {
    "path": "tools/gameplay/field-item-victory-r31-patch.cjs",
    "ref": "4a5ca2b118bab58d509ce6034fa1612f64214f60",
    "sha": "d54d5f9da9dee42bbf54dbe7adffc70a79fbaac3"
  },
  "tools/gameplay/field-result-recovery-r32-patch.cjs": {
    "path": "tools/gameplay/field-result-recovery-r32-patch.cjs",
    "ref": "4a5ca2b118bab58d509ce6034fa1612f64214f60",
    "sha": "abdbc72073f5dd25c881058992c21712dabc3c16"
  },
  "tools/gameplay/field-load-recovery-r34-patch.cjs": {
    "path": "tools/gameplay/field-load-recovery-r34-patch.cjs",
    "ref": "4a5ca2b118bab58d509ce6034fa1612f64214f60",
    "sha": "0070f7ae6eb25672f9615951e13c6732b1f12831"
  },
  "js/save-catalog-guard-candidate.js": {
    "path": "js/save-catalog-guard-candidate.js",
    "ref": "4a5ca2b118bab58d509ce6034fa1612f64214f60",
    "sha": "9be7a7e0835adb456358a4efe49e20156367efae"
  },
  "tools/gameplay/fixtures/owner-r32-fixture.cjs": {
    "path": "tools/gameplay/fixtures/owner-r32-fixture.cjs",
    "ref": "4a5ca2b118bab58d509ce6034fa1612f64214f60",
    "sha": "68cc553e9ed70284cd5860aa4288d1f01b36251c"
  }
};

async function verify(files,log=console.log){
 const load=p=>{const m={exports:{}};new Function('module','require',files[p])(m,()=>{throw Error('unexpected require')});return m.exports};
 const patch=load('tools/gameplay/field-load-recovery-r34-patch.cjs');
 const html=patch.index(load('tools/gameplay/field-result-recovery-r32-patch.cjs')(load('tools/gameplay/field-item-victory-r31-patch.cjs')(files['index.html'])));
 const sl=patch.slots(files['js/save-slots.js']),F=load('tools/gameplay/fixtures/owner-r32-fixture.cjs'),G=load('js/save-catalog-guard-candidate.js');
 const slice=(a,b)=>{const i=html.indexOf(a),j=html.indexOf(b,i);if(i<0||j<i)throw Error('anchors');return html.slice(i,j)};
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const initial={version:30,prologue:{version:2,storyStage:15,moss:{map:'free',x:10,y:20,opened:[],fired:[]}},inventory:{key:{},gear:{},claimed:[]},equipment:{v:1,state:{aidan:{weapon:'oath_sword'}}},members:{aidan:{joined:true,level:2,exp:5},fiona:{joined:true,level:1,exp:15}},active:['aidan','fiona'],gold:56,battleItems:{potion:3,ether:2}};
 function fixture(){
  return new Function('F','G','initial',[
  "const nodes=new Map(),$=id=>{if(!nodes.has(id))nodes.set(id,{style:{},classList:{add(){},remove(){}},querySelector(){return null},addEventListener(){}});return nodes.get(id)};",
  F.body,
  "const SAVE_KEY='windbound_oath_v028',store=new Map(),localStorage=window.localStorage={getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v),removeItem:k=>store.delete(k)};let writes=0;const set=localStorage.setItem,remove=localStorage.removeItem;localStorage.setItem=(k,v)=>{writes++;set(k,v)};localStorage.removeItem=k=>{writes++;remove(k)};",
  "let storyStage=15,attackBattleBusy=true,normalActs=[{who:'aidan'}],generation=1,phase='field_battle',blocked=false,releaseCalls=0,invalidated=0,fail=false,hold=null,allowRelease=true,confirmed=true,notices=[],selectedSaveSlot=1,flags={};const classList={contains:k=>k==='battleMode'&&phase==='field_battle',remove(){}};const document={body:{classList},getElementById:id=>$ ('#'+id),addEventListener(){}};",
  "const PrologueCombat=window.PrologueCombat={get generation(){return generation},cancel(){generation++}};const TrainingCheckpoint={prepare:d=>({data:d,restoreVillage:false}),cancel(){}};const Quest={load(){}};const FieldTalk=window.FieldTalk={load(){}};const Inventory=window.Inventory;",
  "Object.assign(MossForest,{canSave:true,cancelPendingEnter(){}});const MossForestStory={canRestoreFreeRoamMap:()=>true,canRestoreEarlyMap:()=>true,openedFromSave:()=>[],MAP_IDS:{}};",
  "const PrologueProgress={plan:p=>({stage:p.storyStage,kind:'FIELD_MAP'}),eventSnapshot:()=>({}),restoreEventSnapshot(){},async load(){if(fail)throw Error('map failure');if(hold)await hold;phase='field_menu';storyStage=15}};",
  "window.SaveCatalogGuardCandidate=G;window.confirm=()=>confirmed;window.LoadingView={open(){},close(){},async settle(){}};window.LoadingInput={lock(){},release(){}};window.BattleLoading={canSave:true,cancel(){}};function syncStoryEquipment(){}function renderSystemTab(){}function notice(t){notices.push(t)};",
  files['js/load-coordinator.js'],"const LoadCoordinator=window.LoadCoordinator;",
  files['js/save-continue.js'],"const SaveContinue=window.SaveContinue;",
  "const host={get blocksSave(){return blocked},release(){releaseCalls++;if(!allowRelease||LoadCoordinator.phase!=='READY'||phase!=='field_menu'||generation<=1)return {accepted:false};blocked=false;return {accepted:true}}};let fieldCandidateHost=host;",
  slice('function fieldCandidateSaveBlocked()','function readFieldCandidateRuntimeState()'),
  "window.fieldCandidateSaveBlocked=fieldCandidateSaveBlocked;",
  sl,"const SaveSlots=window.SaveSlots;",
  slice('async function applyGrowthData(','function eraseGrowthData()'),
  "const raw=JSON.stringify(initial);SaveSlots.save(1,raw);localStorage.setItem(SAVE_KEY,raw);writes=0;blocked=true;resultOwner={old:true};resultCallback=()=>{throw Error('stale callback')};LoadCoordinator.onInvalidate(()=>{invalidated++});",
  "return {host,lc:LoadCoordinator,slots:SaveSlots,inspect:SaveContinue.inspect,load:loadGrowthData,raw,legacy:()=>localStorage.getItem(SAVE_KEY),counts:()=>({writes,releaseCalls,invalidated,blocked,attackBattleBusy,normalActs:normalActs.length,resultOwner,phase,generation}),stock:()=>({...battleItems}),gold:()=>gold,fail:v=>fail=v,allow:v=>allowRelease=v,confirm:v=>confirmed=v,hold:v=>hold=v,replaceHost:()=>fieldCandidateHost={blocksSave:true,release(){throw Error('wrong host')}},notices};"
  ].join('\n'))(F,G,initial);
 }
 let x=fixture();eq(await x.lc.boot(async()=>{}),true);eq(x.inspect(x.raw).ok,true);
 eq(x.slots.payload(1),x.raw);eq(x.legacy(),x.raw);
 for(const fn of [()=>x.slots.save(2,x.raw),()=>x.slots.remove(1,{confirmed:true})]){let blocked=false;try{fn()}catch(e){blocked=e.message==='Battle transaction active'}eq(blocked,true)}
 eq(x.counts().writes,0);eq(await x.load(1),true);eq(x.lc.phase,'READY');eq(x.counts().releaseCalls,1);eq(x.counts().blocked,false);eq(x.counts().attackBattleBusy,false);eq(x.counts().normalActs,0);eq(x.counts().resultOwner,null);eq(x.stock(),{potion:3,ether:2});eq(x.gold(),56);eq(x.slots.payload(1),x.raw);eq(x.legacy(),x.raw);eq(x.counts().writes,0);
 x=fixture();await x.lc.boot(async()=>{});x.fail(true);eq(await x.load(1),false);eq(x.lc.phase,'FAILED');eq(x.lc.canSave,false);eq(x.counts().blocked,true);eq(x.counts().releaseCalls,0);eq(x.counts().writes,0);eq(x.slots.payload(1),x.raw);x.fail(false);eq(await x.lc.retry(),true);eq(x.counts().blocked,false);eq(x.counts().releaseCalls,1);
 x=fixture();await x.lc.boot(async()=>{});x.allow(false);eq(await x.load(1),false);eq(x.lc.phase,'READY');eq(x.counts().blocked,true);eq(x.counts().releaseCalls,1);eq(x.notices.some(t=>t.includes('保存は保護')),true);
 x=fixture();await x.lc.boot(async()=>{});x.confirm(false);eq(await x.load(1),false);eq(x.counts().releaseCalls,0);eq(x.counts().generation,1);eq(x.counts().blocked,true);
 x=fixture();await x.lc.boot(async()=>{});let resume;const wait=new Promise(r=>resume=r);x.hold(wait);const pending=x.load(1);eq(x.lc.phase,'LOADING');x.lc.supersede();resume();eq(await pending,false);eq(x.counts().releaseCalls,0);eq(x.counts().blocked,true);eq(x.counts().writes,0);
 x=fixture();await x.lc.boot(async()=>{});let done;const wait2=new Promise(r=>done=r);x.hold(wait2);const p=x.load(1);x.replaceHost();done();eq(await p,false);eq(x.counts().releaseCalls,0);eq(x.counts().blocked,true);
 const bad=JSON.parse(x.raw);bad.equipment.state.aidan.weapon='unknown_gear';eq(x.inspect(JSON.stringify(bad)).ok,false);eq(x.inspect('{bad').ok,false);const legacy=JSON.parse(x.raw);delete legacy.version;legacy.prologue.version=1;eq(x.inspect(JSON.stringify(legacy)).ok,true);
 log(JSON.stringify({assertions:n}));return {assertions:n};
}
if(require.main===module){const {execFileSync}=require('node:child_process'),assert=require('node:assert/strict');const files={};for(const [k,v] of Object.entries(PINS)){const b=execFileSync('git',['show',v.ref+':'+v.path]);assert.equal(execFileSync('git',['hash-object','--stdin'],{input:b,encoding:'utf8'}).trim(),v.sha,k);files[k]=b.toString('utf8')}verify(files).catch(e=>{console.error(e);process.exitCode=1})}
module.exports={verify,PINS};
