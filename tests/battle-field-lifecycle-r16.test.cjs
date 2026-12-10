'use strict';
const fs=require('node:fs'),path=require('node:path');
function verify(C,patch,prior,raw,loadSource){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 function make(){
  const w={};const d={getElementById:()=>null,addEventListener(){}};new Function('window','document',loadSource)(w,d);const load=w.LoadCoordinator;load.supersede();
  let ctx={owner:'candidate',phase:'field_battle',storyStage:15,generation:7,encounterId:'forestBat1'},state='running',calls=0,closed=0,resets=0,settleState='handed_off';
  const session={accepted:true,get status(){return state},get unqueued(){return ['aidan']},units:()=>[],begin(){calls++;return {accepted:true}},close(){closed++;state='cancelled';return {state}},settle(){calls++;state=settleState;return {state,accepted:state==='handed_off'}}};
  const settlement={start:()=>session,releaseAfterOwnerReset:()=>{resets++;return {state:'owner_reset'}}},loading={phase:'IDLE'};
  const l=C.create({readContext:()=>ctx,loadCoordinator:load,loading,settlement});
  return {l,load,loading,set:x=>ctx={...ctx,...x},settle:x=>settleState=x,get calls(){return calls},get closed(){return closed},get resets(){return resets}};
 }
 let x=make();eq(x.l.blocksSave,false);x.loading.phase='LOADING';eq(x.l.start({}).reason,'entry_gate');x.loading.phase='IDLE';x.set({storyStage:14});eq(x.l.start({}).reason,'entry_gate');x.set({storyStage:15});let b=x.l.start({});eq(b.accepted,true);eq(x.l.blocksSave,true);eq(x.l.start({}).reason,'lease_busy');eq(b.begin().accepted,true);eq(b.settle().state,'handed_off');eq(b.settle().reason,'lease_stale');eq(x.l.release().reason,'reset_not_proven');x.set({phase:'field_menu',owner:'legacy',encounterId:null});eq(x.l.release().accepted,true);eq(x.l.blocksSave,false);x.set({phase:'field_battle',owner:'candidate',encounterId:'forestBat1'});eq(x.l.start({}).reason,'entry_gate');
 x=make();b=x.l.start({});x.load.supersede();eq(x.l.state,'invalidated');eq(x.closed,1);eq(b.begin().reason,'lease_stale');eq(x.l.blocksSave,true);x.set({phase:'title',owner:'legacy',encounterId:null});eq(x.l.release().reason,'reset_not_proven');x.set({generation:8});eq(x.l.release().accepted,true);eq(x.resets,1);
 x=make();b=x.l.start({});x.settle('defeat_blocked');eq(b.settle().state,'defeat_blocked');eq(x.l.blocksSave,true);x.set({phase:'title',owner:'legacy',encounterId:null,generation:8});eq(x.l.release().accepted,true);eq(x.resets,1);
 x=make();b=x.l.start({});x.set({encounterId:'fieldGob1'});eq(b.begin().reason,'lease_stale');eq(x.closed,1);eq(x.calls,0);
 x=make();b=x.l.start({});x.l.dispose();eq(x.closed,1);eq(b.begin().reason,'lease_stale');eq(x.l.start({}).reason,'lease_busy');eq(x.l.blocksSave,true);
 const out=patch(prior(raw)),a=out.indexOf('function finishAttackBattle(){'),end=out.indexOf("\n$('#attackFiona').onclick=",a),body=out.slice(a,end);
 function victory(){return new Function(`const window={LoadCoordinator:{generation:1}};const PrologueCombat={generation:7,claimVictory:()=>true,koAll(){}};let currentGoblin='forestBat1',attackBattleBusy=false,gold=0,returned=0,cb=null;const timers=[],$=()=>({style:{},classList:{add(){},remove(){}},querySelector(){return null}}),document={body:{classList:{remove(){}}}},BattleActorState={set(){}},MossForest={monsterResult(){returned++}};window.MossForest=MossForest;const hideNormalPartyBattle=()=>{},setNormalCommandDrawer=()=>{},showBattleBanner=()=>{},forestShow=()=>{},VICTORY_POSE_MS=2400,setTimeout=f=>timers.push(f),showBattleResult=(e,g,f)=>{gold+=g;cb=f};
 ${body}
 return {finishAttackBattle,flush:()=>timers.shift()(),click:()=>cb?.(),load:()=>window.LoadCoordinator.generation++,get gold(){return gold},get returned(){return returned}};`)()}
 let v=victory();eq(v.finishAttackBattle(),true);v.load();v.flush();eq(v.gold,0);
 v=victory();v.finishAttackBattle();v.flush();eq(v.gold,6);v.load();v.click();eq(v.returned,0);
 v=victory();v.finishAttackBattle();v.flush();v.click();eq(v.returned,1);
 return n;
}
const read=p=>fs.readFileSync(path.join(__dirname,'..',p),'utf8');console.log('GAMEPLAY-R16 assertions PASS: '+verify(require('../js/battle-field-lifecycle-candidate.js'),require('../tools/gameplay/field-load-generation-r16-patch.cjs'),require('../tools/gameplay/field-victory-r15-patch.cjs'),read('index.html'),read('js/load-coordinator.js')));
