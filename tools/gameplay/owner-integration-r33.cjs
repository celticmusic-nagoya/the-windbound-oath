'use strict';
const BASE="cfefdbb007e8e7e2315efee0875e1922ec289fc2";
const BLOBS={
  "js/battle-field-loadout-candidate.js": "a686370ba3fa064de25d26cbbaf7547ef40b80ed",
  "js/battle-field-presenter-candidate.js": "c85b397219825dcb2212c4691b1eae10a10ad934",
  "js/battle-field-runtime-host-candidate.js": "9038c9689eaa713f6b1fcbf7b8defd1199d07e49",
  "js/battle-field-lifecycle-candidate.js": "0c256822023b25eb8f0da66c7a3096b8a5f6ed13",
  "js/battle-field-settlement-candidate.js": "55653ebe90d3bd17a9e87929758f09854537aa38",
  "js/battle-field-bridge-candidate.js": "b3121c51a61ab85b6fc008635901400e17d04862",
  "js/battle-field-stats-candidate.js": "41c880ff7080fd69841a8110c52156966e7cf51d",
  "js/battle-lab-candidate.js": "4e93f98baac2719c4fb6bd70f33ed7b71174a380",
  "js/party-formation-candidate.js": "bed770acb2c076c78ebaab717cd443804fcbfc34",
  "js/battle-effect-candidate.js": "ac2b15013b621d479b2becb3eca91b3d7a4d8060",
  "js/battle-skill-contract-candidate.js": "b4df803b053fcb4e4c70506a05dbb0b3718b22e6",
  "js/battle-tactics-candidate.js": "36a85c6bb3137e1b991e650fd2d89c33d2e649ad",
  "js/battle-rhythm-candidate.js": "abbc894426c0e863c88a768b8101c44c985118d5",
  "js/battle-action-input-candidate.js": "1c3dd955f252f9a303589999b1fae151bf54cdc1",
  "js/save-catalog-guard-candidate.js": "9be7a7e0835adb456358a4efe49e20156367efae",
  "js/battle-item-victory-candidate.js": "96683fe5dda4991710b8397f26354615f1b93447",
  "tools/gameplay/fixtures/owner-r32-fixture.cjs": "68cc553e9ed70284cd5860aa4288d1f01b36251c",
  "js/battle-field-defeat-candidate.js": "79160d9d7e12598b59ec810e1fd84823c941b57e"
};

function verify(files,log=console.log){
 const cache={};function load(p){if(cache[p])return cache[p].exports;const m={exports:{}};cache[p]=m;new Function('module','exports','require',files[p])(m,m.exports,x=>load('js/'+x.slice(2)));return m.exports}
 const H=load('js/battle-field-runtime-host-candidate.js'),P=load('js/battle-field-presenter-candidate.js'),L=load('js/battle-field-loadout-candidate.js'),V=load('js/battle-item-victory-candidate.js'),F=load('tools/gameplay/fixtures/owner-r32-fixture.cjs'),D=load('js/battle-field-defeat-candidate.js');
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const rollback=new Function('window',F.rollback+';return window.EquipmentData.items')({});
 function fixture({enemyHp=1,enemyAtk=20,enemySpd=1,renderFaults=0,enableDefeat=false}={}){
  return new Function('H','P','L','V','D','rollback','opts',[
   "const nodes=new Map();let renderFaults=opts.renderFaults;const $=id=>{if(id==='#resultGrowth'&&renderFaults>0){renderFaults--;throw Error('render fault')}if(!nodes.has(id))nodes.set(id,{style:{},classList:{add(){},remove(){}},querySelector(){return null}});return nodes.get(id)};",
   F.body,
   "let storyStage=15,currentGoblin='forestBat1',attackBattleBusy=false,phase='field_battle',generation=1,claim=true,owner=null,time=0;const timers=[];const VICTORY_POSE_MS=100;function setTimeout(fn){timers.push(fn)};",
   "const PrologueCombat=window.PrologueCombat={get generation(){return generation},claimVictory(){if(!claim)return false;claim=false;return true},koAll(){}};const BattleActorState={set(){},end(){}};const document={body:{classList:{remove(){}}}};function setNormalCommandDrawer(){}function showBattleBanner(){}function hideNormalPartyBattle(){}function forestShow(){phase='field_menu'};",
   "const lc=Object.assign(window.LoadCoordinator,{phase:'READY',current(g){return g===this.generation},onInvalidate(fn){this.invalidate=fn;return ()=>{}}});",
   "PartyManager.members.aidan.exp=45;PartyManager.join('liam');gold=50;const inventory=window.Inventory;EquipmentManager.setStoryWeapon('aidan','oath_sword');inventory.add('leather_armor');EquipmentManager.equip('aidan','leather_armor');inventory.add('bronze_ring');EquipmentManager.equip('fiona','bronze_ring');",
   "const l=L.prepare({partyManager:PartyManager,rows:{aidan:'front',fiona:'back'},charStats,equipment:EquipmentManager,inventory,rollbackCatalog:rollback,enabledSkills:['fiona.windbloom'],enableItems:true});if(!l.accepted)throw Error(l.reason);",
   "const state=()=>({phase,storyStage,generation,encounterId:phase==='field_battle'?currentGoblin:null,entryReady:true});const ctx=()=>({...state(),owner:owner&&phase==='field_battle'?'candidate':'legacy',loadGeneration:lc.generation,loadPhase:lc.phase});",
   "const tx=V.create({readContext:ctx,inventory,partyManager:PartyManager,readBattleItems:()=>battleItems,readGold:()=>gold,writeGold:n=>{gold=n}});let ticket=null;",
   "let shown=null,locks=0,navigations=[];const defeatPort=D.create({readContext:ctx,policy:window.GameOverPolicy,screen:{get active(){return shown!==null},show(a){shown=a;return true}},title:{returnToTitle(a){navigations.push(a);return true}},lockBattle(){locks++;return true}});const host=H.create({defeatPort:opts.enableDefeat?defeatPort:null,enabled:true,readState:state,loadCoordinator:lc,loading:{phase:'IDLE'},finishAttackBattle,itemVictory:{prepare:tx.prepare,dispatch(t){ticket=t;return finishAttackBattle(t)}},inputPort:{acquire:t=>{if(owner)return false;owner=t;return true},owns:t=>owner===t,release:t=>{if(owner!==t)return false;owner=null;return true}}});",
   "const session=host.start({...l.options,combat:{generation:1,enemies:{normal:[{id:'normal_enemy_0',type:'forest_bat',hp:opts.enemyHp,maxHp:opts.enemyHp,atk:opts.enemyAtk,def:10,spd:opts.enemySpd}]}}});if(!session.accepted)throw Error(session.reason);",
   "const p=P.create({session,clock:()=>time,isCurrent:()=>owner!==null&&phase==='field_battle'&&lc.phase==='READY'&&l.current()});",
   "return {get shown(){return shown},get locks(){return locks},navigations,p,host,session,l,nodes,timers,inventory,party:PartyManager,policy:window.GameOverPolicy,equipment:EquipmentManager,consume:()=>consumeBattleResult(resultOwner),get ticket(){return ticket},get gold(){return gold},get phase(){return phase},get resultOwner(){return resultOwner},set:t=>time=t,load(){lc.invalidate();lc.generation++;generation++;phase='title';clearBattleResultOwner()}};"
  ].join('\n'))(H,P,L,V,D,rollback,{enemyHp,enemyAtk,enemySpd,renderFaults,enableDefeat});
 }
 function win(x){
  eq(x.p.begin().accepted,true);const v=x.p.view(),k=v.commandKey;
  eq(v.units.find(u=>u.id==='aidan').def,16);eq(v.units.find(u=>u.id==='fiona').maxHp,110);
  eq(v.units.find(u=>u.id==='fiona').row,'back');
  eq(x.p.choose(k,'aidan','item.potion','aidan').accepted,true);
  eq(x.p.choose(k,'fiona','attack','normal_enemy_0').accepted,true);eq(x.p.seal(k).accepted,true);
  let a=x.p.advance().action;eq(a.skillId,'item.potion');eq(x.p.finish(a.key,{skip:true}).accepted,true);
  a=x.p.advance().action;eq(a.actorId,'fiona');eq(x.p.finish(a.key,{skip:true}).accepted,true);
  eq(x.p.view().status,'victory');eq(x.p.view().items.used.potion,1);
  eq(x.p.settle().state,'handed_off');eq(x.ticket.state,'armed');eq(x.inventory.count('potion'),4);eq(x.gold,50);eq(x.host.blocksSave,true);
 }
 function committed(x){eq(x.ticket.state,'committed');eq(x.inventory.count('potion'),3);eq(x.inventory.count('ether'),2);eq(x.gold,56);eq(x.party.members.aidan.level,2);eq(x.party.members.aidan.exp,5);eq(x.party.members.fiona.exp,15);eq(x.party.members.liam.exp,15);eq(x.party.members.morwen.exp,0);eq(x.equipment.get('aidan').body,'leather_armor')}
 let x=fixture();win(x);eq(x.timers.length,1);x.timers[0]();committed(x);eq(x.nodes.get('#battleResult').style.display,'grid');x.timers[0]();committed(x);eq(x.consume(),true);eq(x.phase,'field_menu');eq(x.host.release().accepted,true);eq(x.host.blocksSave,false);eq(x.consume(),false);
 x=fixture({renderFaults:1});win(x);x.timers[0]();committed(x);eq(x.resultOwner,null);eq(x.consume(),false);eq(x.host.blocksSave,true);eq(x.timers.length,2);x.timers[1]();committed(x);eq(x.nodes.get('#battleResult').style.display,'grid');eq(x.consume(),true);eq(x.host.release().accepted,true);eq(x.host.blocksSave,false);
 x=fixture({renderFaults:2});win(x);x.timers[0]();x.timers[1]();committed(x);eq(x.resultOwner,null);eq(x.consume(),false);eq(x.timers.length,2);x.timers[0]();eq(x.resultOwner,null);eq(x.host.blocksSave,true);eq(x.host.release().accepted,false);x.load();eq(x.host.release().accepted,true);
 x=fixture();win(x);x.load();x.timers[0]();eq(x.inventory.count('potion'),4);eq(x.gold,50);eq(x.resultOwner,null);eq(x.host.release().accepted,true);
 x=fixture({renderFaults:1});win(x);x.timers[0]();committed(x);x.load();x.timers[1]();eq(x.resultOwner,null);eq(x.gold,56);eq(x.host.release().accepted,true);
 // Actual GameOverPolicy is consulted on actual terminal HP, but no live GameOverScreen dispatch.
 x=fixture({enemyHp:500,enemyAtk:1000,enemySpd:100});
 let k;for(let round=0;round<3&&x.p.view().status!=='defeat';round++){
  eq(x.p.begin().accepted,true);k=x.p.view().commandKey;
  for(const a of x.p.view().actors)eq(x.p.choose(k,a.id,'guard',a.id).accepted,true);
  eq(x.p.seal(k).accepted,true);
  for(let j=0;j<4;j++){const r=x.p.advance();if(!r.accepted)break;eq(x.p.finish(r.action.key,{skip:true}).accepted,true);if(x.p.view().status==='defeat')break}
 }
 eq(x.p.view().status,'defeat');eq(x.policy.decideDefeat({progress:{storyStage:15},activeHp:x.p.view().units.filter(u=>u.side==='party').map(u=>u.hp)}),'GAME_OVER');eq(x.policy.decideDefeat({progress:{storyStage:15},activeHp:[0,1]}),'CONTINUE');eq(x.p.settle().state,'defeat_blocked');eq(x.gold,50);eq(x.inventory.count('potion'),4);eq(x.host.blocksSave,true);x.load();eq(x.host.release().accepted,true);

 x=fixture({enemyHp:500,enemyAtk:1000,enemySpd:100,enableDefeat:true});
 for(let round=0;round<3&&x.p.view().status!=='defeat';round++){
  eq(x.p.begin().accepted,true);k=x.p.view().commandKey;
  for(const a of x.p.view().actors)eq(x.p.choose(k,a.id,'guard',a.id).accepted,true);
  eq(x.p.seal(k).accepted,true);
  for(let j=0;j<4;j++){const r=x.p.advance();if(!r.accepted)break;eq(x.p.finish(r.action.key,{skip:true}).accepted,true);if(x.p.view().status==='defeat')break}
 }
 eq(x.p.view().status,'defeat');const defeat=x.p.settle();eq(defeat.state,'defeat_blocked');eq(defeat.reason,'game_over_shown');eq(x.locks,1);eq(Object.keys(x.shown).sort(),['onLoad','onTitle']);eq(x.p.settle().reason,'stale');eq(x.gold,50);eq(x.inventory.count('potion'),4);eq(x.host.blocksSave,true);eq(x.shown.onLoad(),true);eq(x.navigations,[{openLoad:true}]);eq(x.shown.onTitle(),false);x.load();eq(x.host.release().accepted,true);
 log(JSON.stringify({assertions:n}));return {assertions:n};
}
if(require.main===module){const {execFileSync}=require('node:child_process'),assert=require('node:assert/strict');const files={};for(const [p,sha] of Object.entries(BLOBS)){const b=execFileSync('git',['show',BASE+':'+p]);assert.equal(execFileSync('git',['hash-object','--stdin'],{input:b,encoding:'utf8'}).trim(),sha,p);files[p]=b.toString('utf8')}verify(files)}
module.exports={verify,BLOBS,BASE};
