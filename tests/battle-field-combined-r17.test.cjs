'use strict';
const fs=require('node:fs'),path=require('node:path');
function verify(L,C,patch,prior,loadPatch,raw,loadSource){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const p=patch(loadPatch(prior(raw))),a=p.indexOf('function finishAttackBattle(){'),z=p.indexOf("\n$('#attackFiona').onclick=",a),chars=p.slice(p.indexOf('const CHARACTER_DB='),p.indexOf("const SAVE_KEY=")),click=p.slice(p.indexOf("function consumeBattleResult("),p.indexOf('\nlet forestGobWins='));
 function make({atk=1,hp=100,fail=false}={}){
 const w=new Function(`const window={};const nodes=new Map(),timers=[];let monster=[],ends=[],show=0,claimed=-1,currentGoblin='forestBat1',attackBattleBusy=false;const $=id=>{if(!nodes.has(id))nodes.set(id,{style:{},classList:{add(){},remove(){}},querySelector:()=>null});return nodes.get(id)};const document={getElementById:()=>null,addEventListener(){},body:{classList:{remove(){}}}};const setTimeout=fn=>timers.push(fn),VICTORY_POSE_MS=2400;
 ${loadSource}
 const PrologueCombat={generation:7,enemies:{normal:[{id:'normal_enemy_0',type:'forest_bat',hp:1,maxHp:1,atk:${atk},def:10,spd:200,drain:.6}]},claimVictory(){if(claimed===this.generation)return false;claimed=this.generation;return true},koAll(){this.enemies.normal.forEach(e=>e.hp=0)}};window.PrologueCombat=PrologueCombat;
 const BattleActorState={set(){},end(...x){ends.push(x)}},MossForest={monsterResult:v=>monster.push(v)};window.MossForest=MossForest;const hideNormalPartyBattle=()=>{},setNormalCommandDrawer=()=>{},showBattleBanner=()=>{},forestShow=()=>show++;
 ${chars}
 ${p.slice(a,z)}
 ${click}
 PartyManager.members.aidan.level=10;PartyManager.members.fiona.level=10;const stat=id=>({...charStats(id),maxHp:${hp}});
 return {load:window.LoadCoordinator,PartyManager,stat,PrologueCombat,finishAttackBattle,clearBattleResultOwner,showBattleResult,flush:()=>{while(timers.length)timers.shift()()},handler:()=>$('#resultContinue').onclick,get gold(){return gold},get monster(){return monster},get ends(){return ends},get show(){return show},get visible(){return $('#battleResult').style.display}};`)();
 w.load.supersede();let ctx={owner:'candidate',phase:'field_battle',storyStage:15,encounterId:'forestBat1'};const read=()=>({...ctx,generation:w.PrologueCombat.generation});let calls=0;
 const settlement=C.create({readContext:read,finishAttackBattle:()=>{calls++;if(fail)throw Error('owner failure');return w.finishAttackBattle()}});
 const life=L.create({readContext:read,loadCoordinator:w.load,loading:{phase:'IDLE'},settlement});
 const opts={partyManager:w.PartyManager,charStats:w.stat,equipment:{attackProfiles:ids=>Object.fromEntries(ids.map(id=>[id,null]))},combat:w.PrologueCombat};
 return {w,life,opts,start:()=>life.start(opts),set:c=>ctx={...ctx,...c},get calls(){return calls}};
 }
 function round(b,skill='attack'){eq(b.begin().accepted,true);for(const id of b.unqueued)eq(b.choose(id,skill,skill==='guard'?id:'normal_enemy_0').accepted,true);eq(b.seal().accepted,true);for(let i=0;i<8&&b.status==='execute';i++){const a=b.advance(0);if(!a.accepted)break;eq(b.finish({skip:true}).accepted,true)}}
 let x=make(),b=x.start();round(b);eq(b.status,'victory');eq(b.settle().state,'handed_off');eq(x.life.blocksSave,true);eq(x.life.release().reason,'reset_not_proven');x.w.flush();eq(x.w.gold,6);const old=x.w.handler();eq(old(),true);eq(old(),false);eq(x.w.ends.length,7);eq(x.w.monster,[true]);x.set({phase:'field_menu',owner:'legacy',encounterId:null});eq(x.life.release().accepted,true);eq(x.life.blocksSave,false);
 x=make();b=x.start();round(b);b.settle();x.w.load.supersede();x.w.flush();eq(x.w.gold,0);eq(x.life.state,'invalidated');x.w.PrologueCombat.generation++;x.set({phase:'title',owner:'legacy',encounterId:null});eq(x.life.release().accepted,true);
 x=make();b=x.start();round(b);b.settle();x.w.flush();const stale=x.w.handler();x.w.load.supersede();eq(stale(),false);eq(x.w.ends.length,0);eq(x.w.monster,[]);eq(x.w.visible,'none');
 x=make();b=x.start();round(b);b.settle();x.w.flush();const saved=x.w.handler();x.w.PrologueCombat.generation++;x.w.showBattleResult(0,0,()=>{});const fresh=x.w.handler();eq(saved(),false);eq(x.w.visible,'grid');eq(x.w.ends.length,0);eq(fresh(),true);eq(x.w.ends.length,7);
 x=make();b=x.start();round(b);b.settle();x.w.flush();const cleared=x.w.handler();x.w.clearBattleResultOwner();eq(cleared(),false);eq(x.w.ends.length,0);
 x=make({fail:true});b=x.start();round(b);eq(b.settle().state,'handoff_uncertain');eq(x.calls,1);eq(b.settle().reason,'lease_stale');eq(x.life.blocksSave,true);x.w.PrologueCombat.generation++;x.set({phase:'title',owner:'legacy',encounterId:null});eq(x.life.release().accepted,true);
 x=make({atk:1000,hp:1});b=x.start();for(let i=0;i<4&&b.status!=='defeat';i++)round(b,'guard');eq(b.status,'defeat');eq(b.settle().state,'defeat_blocked');eq(x.w.gold,0);eq(x.life.blocksSave,true);x.w.PrologueCombat.generation++;x.set({phase:'title',owner:'legacy',encounterId:null});eq(x.life.release().accepted,true);return n;
}
const read=p=>fs.readFileSync(path.join(__dirname,'..',p),'utf8');console.log('GAMEPLAY-R17 combined assertions PASS: '+verify(require('../js/battle-field-lifecycle-candidate.js'),require('../js/battle-field-settlement-candidate.js'),require('../tools/gameplay/field-result-owner-r17-patch.cjs'),require('../tools/gameplay/field-victory-r15-patch.cjs'),require('../tools/gameplay/field-load-generation-r16-patch.cjs'),read('index.html'),read('js/load-coordinator.js')));
