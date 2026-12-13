'use strict';
const PINS={
  "js/battle-field-loadout-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "a686370ba3fa064de25d26cbbaf7547ef40b80ed"
  },
  "js/battle-field-presenter-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "c85b397219825dcb2212c4691b1eae10a10ad934"
  },
  "js/battle-field-runtime-host-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "9038c9689eaa713f6b1fcbf7b8defd1199d07e49"
  },
  "js/battle-field-lifecycle-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "0c256822023b25eb8f0da66c7a3096b8a5f6ed13"
  },
  "js/battle-field-settlement-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "55653ebe90d3bd17a9e87929758f09854537aa38"
  },
  "js/battle-field-bridge-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "b3121c51a61ab85b6fc008635901400e17d04862"
  },
  "js/battle-field-stats-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "41c880ff7080fd69841a8110c52156966e7cf51d"
  },
  "js/battle-lab-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "4e93f98baac2719c4fb6bd70f33ed7b71174a380"
  },
  "js/party-formation-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "bed770acb2c076c78ebaab717cd443804fcbfc34"
  },
  "js/battle-effect-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "ac2b15013b621d479b2becb3eca91b3d7a4d8060"
  },
  "js/battle-skill-contract-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "b4df803b053fcb4e4c70506a05dbb0b3718b22e6"
  },
  "js/battle-tactics-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "36a85c6bb3137e1b991e650fd2d89c33d2e649ad"
  },
  "js/battle-rhythm-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "abbc894426c0e863c88a768b8101c44c985118d5"
  },
  "js/battle-action-input-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "1c3dd955f252f9a303589999b1fae151bf54cdc1"
  },
  "js/save-catalog-guard-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "9be7a7e0835adb456358a4efe49e20156367efae"
  },
  "js/battle-item-victory-candidate.js": {
    "ref": "9f6d5029d4dcd15417de251ac85e51559cc018fa",
    "sha": "96683fe5dda4991710b8397f26354615f1b93447"
  },
  "tools/gameplay/fixtures/r38-load-inputs.json":{"ref":"c8c98c38f89f05f66022fb50ec99558aa33fbedc","sha":"3528f99e90bbf73a45843a07c1cf8bca039d0faf"}
};

async function verify(files,log=console.log){
 const bundled=JSON.parse(files['tools/gameplay/fixtures/r38-load-inputs.json']);for(const [p,v] of Object.entries(bundled))files[p]=v.content;
 const cache={};function load(p){if(cache[p])return cache[p].exports;const m={exports:{}};cache[p]=m;new Function('module','exports','require',files[p])(m,m.exports,x=>load('js/'+x.slice(2)));return m.exports}
 const H=load('js/battle-field-runtime-host-candidate.js'),P=load('js/battle-field-presenter-candidate.js'),L=load('js/battle-field-loadout-candidate.js'),V=load('js/battle-item-victory-candidate.js'),G=load('js/save-catalog-guard-candidate.js'),F=load('tools/gameplay/fixtures/owner-r32-fixture.cjs'),X=load('tools/gameplay/fixtures/owner-r36-load-fixture.cjs');
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const patch37=load('tools/gameplay/field-load-model-r37-patch.cjs'),patch38=load('tools/gameplay/field-load-proof-r38-patch.cjs'),patch=s=>patch38(patch37(s));
 const rollback=new Function('window',F.rollback+';return window.EquipmentData.items')({});
 const saved={version:30,prologue:{version:2,storyStage:15,defeated:['moss_corruption_01','moss_corruption_02','moss_corruption_03'],attackStep:2,moss:{map:'fort_dunvall_01_courtyard',x:10,y:20,opened:['tr_a1_hollow'],fired:['event1'],facing:{dir:'left',flip:false}}},inventory:{key:{},gear:{},claimed:[]},equipment:{v:1,state:{aidan:{weapon:'oath_sword'}}},members:{aidan:{joined:true,level:3,exp:9},fiona:{joined:true,level:2,exp:11}},active:['aidan','fiona'],gold:80,battleItems:{potion:2,ether:1},quests:{q_oldman_rune:'reported'},talk:{seen:[],cycle:{},flags:{after_load:true}}};
 async function fixture({failMap=false,releaseFault=false,renderFaults=0,settleFault=false,rollbackFault=false,mapFault=null,saveData=saved}={}){
  return await new Function('H','P','L','V','G','rollback','saved','opts',[
  "const nodes=new Map(),classes=new Set(['battleMode','normalBattleMode']);let renderFaults=opts.renderFaults;const $=id=>{if(id==='#resultGrowth'&&renderFaults>0){renderFaults--;throw Error('render fault')}if(!nodes.has(id))nodes.set(id,{style:{},classList:{add(){},remove(){}},querySelector(){return null},addEventListener(){}});return nodes.get(id)};",
  F.body,
  "const document={body:{classList:{contains:k=>classes.has(k),remove:(...k)=>k.forEach(x=>classes.delete(x)),toggle:(k,v)=>v?classes.add(k):classes.delete(k)}},getElementById:id=>$ ('#'+id),querySelector:id=>$(id),addEventListener(){}};",
  "const SAVE_KEY='windbound_oath_v028',store=new Map(),localStorage=window.localStorage={getItem:k=>store.get(k)??null,setItem:(k,v)=>{writes++;store.set(k,v)},removeItem:k=>{writes++;store.delete(k)}};let writes=0;",
  "let storyStage=15,currentGoblin='forestBat1',attackBattleBusy=false,normalActs=[],forestActive=false,generation=1,claim=true,owner=null,time=0,fail=opts.failMap,releaseFault=opts.releaseFault,releaseCalls=0,confirmed=true,hold=null,flags={},selectedSaveSlot=1,notices=[];const timers=[];const VICTORY_POSE_MS=100;function setTimeout(fn){timers.push(fn)};",
  "const PrologueCombat=window.PrologueCombat={get generation(){return generation},claimVictory(){if(!claim)return false;claim=false;return true},koAll(){},cancel(){generation++}};const BattleActorState={set(){},end(){}};function setNormalCommandDrawer(){}function showBattleBanner(){}function hideNormalPartyBattle(){}function forestShow(){forestActive=true;MossForest.active=true;MossForest.canSave=true}",
  "const TrainingCheckpoint={prepare:d=>({data:d,restoreVillage:false}),cancel(){}};const Inventory=window.Inventory;Object.assign(MossForest,{active:false,canSave:false,busy:false,entering:false,recoveryRequired:false,cancelPendingEnter(){}});window.addEventListener=()=>{};let forestGobWins=0,louFound=false,attackStep=1,northPhase=0,forestStoneSeen=false,currentObjective='before',subQuests={},px=420,py=1160;const addEventListener=()=>{};const RildeVillage=window.RildeVillage={enabled:()=>true};let mapFault=opts.mapFault,entered=[],mapState={};Object.assign(MossForest,{reset(){this.active=false;this.canSave=false;this.map=null;this.mapId=null},restoreState(s){mapState=JSON.parse(JSON.stringify(s))},setFlag(){},syncSymbols(){},async enter(o){entered.push(JSON.parse(JSON.stringify(o)));if(fail)throw Error('map failure');if(hold)await hold;LoadCoordinator.assertCurrent(o.loadToken);this.mapId=mapFault==='map'?'wrong':o.map;this.feet={x:mapFault==='position'?999:o.x+17,y:o.y+42};if(mapFault==='nan')this.feet.x=NaN;this.active=mapFault!=='inactive';this.canSave=mapFault!=='locked';this.busy=mapFault==='busy';this.entering=mapFault==='entering';this.recoveryRequired=mapFault==='recovery';this.map={id:this.mapId};return this.map}});",
  files["js/field/quest-data.js"],"const QuestData=window.QuestData;",files["js/quest.js"],"const actualQuest=window.Quest;const Quest={...actualQuest,load(d){if(opts.rollbackFault&&LoadCoordinator.phase==='FAILED')throw Error('rollback fault');actualQuest.load(d)}};",files["js/field/field-talk.js"],"const FieldTalk=window.FieldTalk;",
  files["js/field/moss-forest-story.js"],"const MossForestStory=window.MossForestStory;",
  "function devResetScreens(t){LoadCoordinator.assertCurrent(t);clearBattleResultOwner();MossForest.active=false;MossForest.canSave=false}function renderJournal(){}",files["js/prologue-progress.js"],"const PrologueProgress=window.PrologueProgress;PrologueProgress.seed(3);",
  "window.SaveCatalogGuardCandidate=G;window.confirm=()=>confirmed;window.LoadingView={open(){},close(){},async settle(){if(opts.settleFault&&LoadCoordinator.phase==='LOADING')throw Error('settle fault')}};window.LoadingInput={lock(){},release(){}};window.BattleLoading={canSave:true,cancel(){},phase:'IDLE',busy:false};window.TitleScreen={active:()=>false};function syncStoryEquipment(){}function renderSystemTab(){}function notice(t){notices.push(t)};",
  files['js/load-coordinator.js'],"const LoadCoordinator=window.LoadCoordinator;",
  files['js/save-continue.js'],"const SaveContinue=window.SaveContinue;",
  "let fieldCandidateHost=null;",X.guard,X.readState,"window.fieldCandidateSaveBlocked=fieldCandidateSaveBlocked;",
  X.slots,"const SaveSlots=window.SaveSlots;",patch(X.load),
  "const raw=JSON.stringify(saved);SaveSlots.save(1,raw);localStorage.setItem(SAVE_KEY,raw);writes=0;",
  "PartyManager.members.aidan.exp=45;gold=50;Quest.accept('q_emma_charm');FieldTalk.setFlag('before_load');EquipmentManager.setStoryWeapon('aidan','oath_sword');Inventory.add('leather_armor');EquipmentManager.equip('aidan','leather_armor');",
  "const l=L.prepare({partyManager:PartyManager,rows:{aidan:'front',fiona:'back'},charStats,equipment:EquipmentManager,inventory:Inventory,rollbackCatalog:rollback,enableItems:true,enabledSkills:['fiona.windbloom']});if(!l.accepted)throw Error(l.reason);",
  "const ctx=()=>({...readFieldCandidateRuntimeState(),owner:owner&&classes.has('battleMode')?'candidate':'legacy',loadGeneration:LoadCoordinator.generation,loadPhase:LoadCoordinator.phase});let ticket=null;const tx=V.create({readContext:ctx,inventory:Inventory,partyManager:PartyManager,readBattleItems:()=>battleItems,readGold:()=>gold,writeGold:n=>{gold=n}});",
  "return (async()=>{if(!await LoadCoordinator.boot(async()=>{}))throw Error('boot');const host=H.create({enabled:true,readState:readFieldCandidateRuntimeState,loadCoordinator:LoadCoordinator,loading:window.BattleLoading,finishAttackBattle,itemVictory:{prepare:tx.prepare,dispatch(t){ticket=t;return finishAttackBattle(t)}},inputPort:{acquire:t=>{if(owner)return false;owner=t;return true},owns:t=>owner===t,release:t=>{releaseCalls++;if(releaseFault||owner!==t)return false;owner=null;return true}}});fieldCandidateHost=host;",
  "const session=host.start({...l.options,combat:{generation:1,enemies:{normal:[{id:'normal_enemy_0',type:'forest_bat',hp:1,maxHp:1,atk:20,def:10,spd:1}]}}});if(!session.accepted)throw Error(session.reason);const p=P.create({session,clock:()=>time,isCurrent:()=>owner!==null&&classes.has('battleMode')&&LoadCoordinator.phase==='READY'&&l.current()});",
  "return {p,host,session,lc:LoadCoordinator,slots:SaveSlots,raw,legacy:()=>localStorage.getItem(SAVE_KEY),load:loadGrowthData,inspect:SaveContinue.inspect,timers,notices,get ticket(){return ticket},get resultOwner(){return resultOwner},get gold(){return gold},get stock(){return {...battleItems}},get aidan(){return {...PartyManager.members.aidan}},model:captureCandidateLoadModel,get attackStep(){return attackStep},entered,get mapState(){return mapState},get mapId(){return MossForest.mapId},get feet(){return MossForest.feet},mapFault:v=>mapFault=v,get writes(){return writes},get releaseCalls(){return releaseCalls},get owner(){return owner},state:readFieldCandidateRuntimeState,fail:v=>fail=v,releaseFault:v=>releaseFault=v,hold:v=>hold=v,confirm:v=>confirmed=v,consume:()=>consumeBattleResult(resultOwner),retryRelease:()=>host.release()}})();"
  ].join('\n'))(H,P,L,V,G,rollback,saveData,{failMap,releaseFault,renderFaults,settleFault,rollbackFault,mapFault});
 }
 function win(x){
  eq(x.p.begin().accepted,true);const k=x.p.view().commandKey;
  eq(x.p.choose(k,'aidan','item.potion','aidan').accepted,true);
  eq(x.p.choose(k,'fiona','attack','normal_enemy_0').accepted,true);eq(x.p.seal(k).accepted,true);
  let a=x.p.advance().action;eq(a.skillId,'item.potion');eq(x.p.finish(a.key,{skip:true}).accepted,true);
  a=x.p.advance().action;eq(a.actorId,'fiona');eq(x.p.finish(a.key,{skip:true}).accepted,true);eq(x.p.view().status,'victory');
  eq(x.p.settle().state,'handed_off');eq(x.ticket.state,'armed');eq(x.host.blocksSave,true);
 }
 function retained(x){eq(x.slots.payload(1),x.raw);eq(x.legacy(),x.raw);eq(x.writes,0)}
 function restored(x){eq(x.stock,{potion:2,ether:1});eq(x.gold,80);eq(x.aidan.level,3);eq(x.aidan.exp,9);eq(x.resultOwner,null)}
 let x=await fixture();eq(x.host.blocksSave,true);eq(x.lc.phase,'READY');eq(x.inspect(x.raw).ok,true);eq(x.p.begin().accepted,true);
 const old=x.p.view().commandKey;eq(x.p.choose(old,'aidan','item.potion','aidan').accepted,true);
 eq(await x.load(1),true);eq(x.lc.phase,'READY');eq(x.host.blocksSave,false);eq(x.owner,null);eq(x.releaseCalls,1);eq(x.p.seal(old).reason,'stale');restored(x);retained(x);
 x=await fixture({failMap:true});win(x);const before=x.model();eq(await x.load(1),false);eq(x.lc.phase,'FAILED');eq(x.host.blocksSave,true);eq(x.releaseCalls,0);eq(x.p.settle().reason,'stale');x.timers[0]();eq(x.ticket.state,'armed');eq(x.gold,50);eq(x.stock,{potion:4,ether:2});eq(x.model(),before);eq(x.attackStep,2);eq(x.state().phase,'other');eq(x.host.release().accepted,false);retained(x);
 let blocked=false;try{x.slots.save(2,x.raw)}catch(e){blocked=e.message==='Battle transaction active'}eq(blocked,true);
 x.fail(false);eq(await x.lc.retry(),true);eq(x.host.blocksSave,false);eq(x.releaseCalls,1);eq(x.owner,null);restored(x);retained(x);
 x=await fixture();win(x);eq(await x.load(1),true);x.timers[0]();eq(x.ticket.state,'armed');restored(x);eq(x.host.blocksSave,false);retained(x);
 x=await fixture({renderFaults:1});win(x);x.timers[0]();eq(x.ticket.state,'committed');eq(x.gold,56);eq(x.stock.potion,3);eq(x.timers.length,2);eq(x.resultOwner,null);eq(await x.load(1),true);x.timers[1]();restored(x);eq(x.host.blocksSave,false);retained(x);
 x=await fixture({releaseFault:true});win(x);eq(await x.load(1),false);eq(x.lc.phase,'READY');eq(x.host.blocksSave,true);eq(x.host.state,'quarantined');eq(x.releaseCalls,1);x.releaseFault(false);eq(x.retryRelease().accepted,true);eq(x.host.blocksSave,false);eq(x.releaseCalls,2);restored(x);retained(x);
 x=await fixture();x.confirm(false);eq(await x.load(1),false);eq(x.host.blocksSave,true);eq(x.state().generation,1);eq(x.releaseCalls,0);retained(x);
 x=await fixture();win(x);let resume;const hold=new Promise(r=>resume=r);x.hold(hold);const pending=x.load(1);eq(x.lc.phase,'LOADING');eq(x.host.blocksSave,true);x.lc.supersede();resume();eq(await pending,false);eq(x.host.blocksSave,true);eq(x.releaseCalls,0);eq(x.host.release().accepted,false);x.timers[0]();eq(x.resultOwner,null);eq(x.gold,80);eq(x.stock,{potion:2,ether:1});retained(x);
 x=await fixture({settleFault:true});win(x);const beforeSettle=x.model();eq(await x.load(1),false);eq(x.lc.phase,'FAILED');eq(x.host.blocksSave,true);eq(x.model(),beforeSettle);eq(x.releaseCalls,0);retained(x);
 x=await fixture({failMap:true,rollbackFault:true});win(x);eq(await x.load(1),false);eq(x.lc.phase,'FAILED');eq(x.host.blocksSave,true);eq(x.releaseCalls,0);eq(x.notices.some(t=>t.includes('保存は保護')),true);retained(x);

 // Actual story router passes exact map, saved coordinates, facing and generation to the mocked map engine.
 x=await fixture();eq(await x.load(1),true);eq(x.entered.length,1);const entry=x.entered[0];
 eq(entry.map,'fort_dunvall_01_courtyard');eq(entry.x,10);eq(entry.y,20);eq(entry.verifyReachable,true);eq(entry.facing,{dir:'left',flip:false});eq(entry.loadToken,x.lc.generation);eq(x.mapState.opened,['tr_a1_hollow']);eq(x.mapState.fired,['event1']);eq(x.feet,{x:27,y:62});eq(x.host.blocksSave,false);retained(x);
 for(const fault of ['map','position','nan','inactive','locked','busy','entering','recovery']){
  x=await fixture({mapFault:fault});const before=x.model();eq(await x.load(1),false);eq(x.lc.phase,'FAILED');eq(x.host.blocksSave,true);eq(x.releaseCalls,0);eq(x.model(),before);retained(x);
  x.mapFault(null);eq(await x.lc.retry(),true);eq(x.host.blocksSave,false);restored(x);retained(x);
 }
 const bad=JSON.parse(x.raw);bad.prologue.moss.map='unknown_map';eq(x.inspect(JSON.stringify(bad)).ok,false);
 bad.prologue.moss.map='fort_dunvall_01_courtyard';bad.prologue.defeated=[];eq(x.inspect(JSON.stringify(bad)).ok,false);
 log(JSON.stringify({assertions:n}));return {assertions:n};
}
if(require.main===module){const {execFileSync}=require('node:child_process'),assert=require('node:assert/strict');const files={};for(const [p,v] of Object.entries(PINS)){const b=execFileSync('git',['show',v.ref+':'+p]);assert.equal(execFileSync('git',['hash-object','--stdin'],{input:b,encoding:'utf8'}).trim(),v.sha,p);files[p]=b.toString('utf8')}verify(files).catch(e=>{console.error(e);process.exitCode=1})}
module.exports={verify,PINS};
