'use strict';
const fs=require('node:fs'),path=require('node:path');
function verify(C,patch,raw){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const patched=patch(raw),a=patched.indexOf('function finishAttackBattle(){'),end=patched.indexOf("\n$('#attackFiona').onclick=",a);
 const chars=raw.slice(raw.indexOf('const CHARACTER_DB='),raw.indexOf("const SAVE_KEY=")),click=raw.slice(raw.indexOf("$('#resultContinue').onclick="),raw.indexOf('\nlet forestGobWins='));
 function make({throwFinish=false,enemyAtk=1,allyHp=100}={}){
  const w=new Function(`const window={};const nodes=new Map(),timers=[];let monster=[],show=0,storyDefeat=0,claimed=-1,currentGoblin='forestBat1',attackBattleBusy=false;const $=id=>{if(!nodes.has(id))nodes.set(id,{style:{},classList:{add(){},remove(){}},querySelector:()=>null});return nodes.get(id)};const document={body:{classList:{remove(){}}}};const setTimeout=fn=>timers.push(fn);const VICTORY_POSE_MS=2400;
 const PrologueCombat={generation:7,enemies:{normal:[{id:'normal_enemy_0',type:'forest_bat',hp:1,maxHp:1,atk:${enemyAtk},def:10,spd:200,drain:.6}]},claimVictory(){if(claimed===this.generation)return false;claimed=this.generation;return true},koAll(){this.enemies.normal.forEach(e=>e.hp=0)}};
 const BattleActorState={set(){},end(){}};const MossForest={monsterResult:v=>monster.push(v)};window.MossForest=MossForest;const PrologueProgress={defeat(){storyDefeat++}};const hideNormalPartyBattle=()=>{},setNormalCommandDrawer=()=>{},showBattleBanner=()=>{},forestShow=()=>show++;
 ${chars}
 ${patched.slice(a,end)}
 ${click}
 PartyManager.members.aidan.level=10;PartyManager.members.fiona.level=10;PartyManager.join('liam');PartyManager.active=['aidan','fiona'];
 const stat=id=>({...charStats(id),maxHp:${allyHp}});
 return {PartyManager,stat,PrologueCombat,finishAttackBattle,flush:()=>{while(timers.length)timers.shift()()},click:()=>$('#resultContinue').onclick(),get gold(){return gold},get monster(){return monster},get show(){return show},get storyDefeat(){return storyDefeat},get queued(){return timers.length}};`)();
  let ctx={owner:'candidate',phase:'field_battle',generation:7,encounterId:'forestBat1',storyStage:15};let calls=0;
  const c=C.create({readContext:()=>ctx,finishAttackBattle:()=>{calls++;if(throwFinish)throw Error('owner failure');return w.finishAttackBattle()}});
  const opts={partyManager:w.PartyManager,charStats:w.stat,equipment:{attackProfiles:ids=>Object.fromEntries(ids.map(id=>[id,null]))},combat:w.PrologueCombat};
  return {w,c,opts,start:()=>c.start(opts),setCtx:x=>ctx={...ctx,...x},get calls(){return calls}};
 }
 function round(b,skill){eq(b.begin().accepted,true);for(const id of b.unqueued)eq(b.choose(id,skill,skill==='guard'?id:'normal_enemy_0').accepted,true);eq(b.seal().accepted,true);for(let i=0;i<8&&b.status==='execute';i++){const act=b.advance(0);if(!act.accepted)break;eq(b.finish({skip:true}).accepted,true)}}
 function fight(x){const b=x.start();eq(b.accepted,true);round(b,'attack');return b}
 let x=make(),b=fight(x);eq(b.status,'victory');eq(x.c.start(x.opts).reason,'generation_used');eq(x.w.gold,0);eq(b.settle().state,'handed_off');eq(x.calls,1);eq(b.settle().reason,'not_current');eq(x.w.queued,1);x.w.flush();eq(x.w.gold,6);eq(x.w.PartyManager.members.aidan.exp,15);eq(x.w.PartyManager.members.liam.exp,15);eq(x.w.PartyManager.members.morwen.exp,0);eq(x.w.storyDefeat,0);eq(x.w.monster,[]);x.w.click();x.w.click();eq(x.w.monster,[true]);eq(x.w.show,1);eq(x.w.finishAttackBattle(),false);eq(x.w.gold,6);
 x=make();b=fight(x);x.setCtx({generation:8});eq(b.settle().reason,'not_current');eq(x.calls,0);
 x=make();b=fight(x);eq(b.settle().state,'handed_off');x.w.PrologueCombat.generation++;x.w.flush();eq(x.w.gold,0);
 x=make();b=fight(x);b.settle();x.w.flush();x.w.PrologueCombat.generation++;x.w.click();eq(x.w.monster,[]);eq(x.w.show,0);eq(x.w.gold,6);
 x=make({throwFinish:true});b=fight(x);eq(b.settle().state,'handoff_uncertain');eq(b.settle().reason,'not_current');eq(x.calls,1);eq(x.c.releaseAfterOwnerReset().reason,'reset_not_proven');x.setCtx({generation:8,phase:'field_menu'});eq(x.c.releaseAfterOwnerReset().state,'owner_reset');
 x=make();x.setCtx({owner:'legacy'});eq(x.start().reason,'owner_or_context');x.setCtx({owner:'candidate',storyStage:14});eq(x.start().reason,'owner_or_context');
 x=make({enemyAtk:1000,allyHp:1});b=x.start();for(let i=0;i<4&&b.status!=='defeat';i++)round(b,'guard');eq(b.status,'defeat');eq(b.settle().state,'defeat_blocked');eq(x.calls,0);eq(x.w.gold,0);eq(x.w.monster,[]);return n;
}
console.log('GAMEPLAY-R15 settlement assertions PASS: '+verify(require('../js/battle-field-settlement-candidate.js'),require('../tools/gameplay/field-victory-r15-patch.cjs'),fs.readFileSync(path.join(__dirname,'../index.html'),'utf8')));
