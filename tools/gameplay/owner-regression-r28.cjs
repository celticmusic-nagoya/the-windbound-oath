'use strict';
const BASE="e1eb9e18d60efcd765f79c7e0515c2d6fb098f5c";
const BLOBS={
  "js/battle-field-presenter-candidate.js": "9686a2185d4bb9c8eb1b551520962039c918aa5b",
  "js/battle-field-runtime-host-candidate.js": "daf92e8571e60e1b8ae37eca95c35e26d3287f0e",
  "js/battle-field-lifecycle-candidate.js": "6513e746b2318e2e6742aa6fdf8d108a4aaad86b",
  "js/battle-field-settlement-candidate.js": "666a2b4e8048e253fbc258a9245887f945b23d9f",
  "js/battle-field-bridge-candidate.js": "3e011c385f1bbf714c91e0535f78271e46c409e8",
  "js/battle-field-stats-candidate.js": "41c880ff7080fd69841a8110c52156966e7cf51d",
  "js/battle-lab-candidate.js": "667613ce2b886436518dd04b60af4bbf7974836c",
  "js/party-formation-candidate.js": "bed770acb2c076c78ebaab717cd443804fcbfc34",
  "js/battle-effect-candidate.js": "c3aa31ebdfa54be7637321b79bde2741bd2f4464",
  "js/battle-skill-contract-candidate.js": "a32bf6e2cff0a566d89b0d4619ce7e69a1a3b35f",
  "js/battle-tactics-candidate.js": "36a85c6bb3137e1b991e650fd2d89c33d2e649ad",
  "js/battle-rhythm-candidate.js": "abbc894426c0e863c88a768b8101c44c985118d5",
  "js/battle-action-input-candidate.js": "1c3dd955f252f9a303589999b1fae151bf54cdc1"
};
function verify(files,log=console.log){
 const cache={};function load(p){if(cache[p])return cache[p].exports;const m={exports:{}};cache[p]=m;new Function('module','exports','require',files[p])(m,m.exports,x=>load('js/'+x.replace(/^\.\//,'')));return m.exports}
 const H=load('js/battle-field-runtime-host-candidate.js'),P=load('js/battle-field-presenter-candidate.js');
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const modes=[];
 function make(id,{profile='attack',enemySpd=1,enemyHp=500,enemyAtk=20,skills=[],costs={},row='front'}={}){
  let time=0,valid=true,owner=null,finish=0;const state={phase:'field_battle',storyStage:15,generation:1,encounterId:'forestBat1',entryReady:true};
  const lc={phase:'READY',generation:0,current(g){return g===this.generation},onInvalidate(fn){this.invalidate=fn;return ()=>{}}};
  const host=H.create({enabled:true,readState:()=>({...state}),loadCoordinator:lc,loading:{phase:'IDLE'},finishAttackBattle:()=>{finish++;return true},inputPort:{acquire:t=>{if(owner)return false;owner=t;return true},owns:t=>owner===t,release:t=>{if(owner!==t)return false;owner=null;return true}}});
  const session=host.start({partyManager:{active:[id],members:{[id]:{joined:true,level:10}}},rows:{[id]:row},charStats:()=>({maxHp:100,maxMp:40,atk:30,def:10,mag:20,spd:30,cri:0}),equipment:{attackProfiles:()=>({[id]:profile})},combat:{generation:1,enemies:{normal:[{id:'normal_enemy_0',type:'forest_bat',hp:enemyHp,maxHp:enemyHp,atk:enemyAtk,def:10,spd:enemySpd}]}},enabledSkills:skills,costOverrides:costs});
  eq(session.accepted,true);
  const p=P.create({session,clock:()=>time,isCurrent:()=>valid&&owner!==null&&lc.phase==='READY'&&state.phase==='field_battle'});
  return {p,host,session,lc,state,id,set:t=>time=t,lose:()=>{valid=false},get finish(){return finish}};
 }
 function plan(x,skill='attack',target='normal_enemy_0'){
  if(skill==='dancer.inspire')target=undefined;
  eq(x.p.begin().accepted,true);const v=x.p.view(),k=v.commandKey;eq(v.actors[0].id,x.id);eq(v.actors[0].commands.some(c=>c.id===skill&&c.available),true);
  eq(x.p.choose({},x.id,skill,target).reason,'stale_command');eq(x.p.targets(k,x.id,skill).length>0,true);
  eq(x.p.choose(k,x.id,skill,target).accepted,true);eq(x.p.choose(k,x.id,skill,target).accepted,false);eq(x.p.seal(k).accepted,true);eq(x.p.seal(k).reason,'stale_command');
  const a=x.p.advance().action;eq(x.p.advance().reason,'action_pending');return a;
 }
 function timed(x,a,mode){eq(a.mode,mode);modes.push(mode);eq(x.p.finish(a.key).reason,'input_pending');eq(x.p.input({},{}).reason,'stale_action');eq(x.p.input(a.key,{repeat:true}).reason,'repeat_or_secondary');eq(x.p.input(a.key,{primary:false}).reason,'repeat_or_secondary');x.set(a.impactAt);const t=x.p.input(a.key,{at:-100,token:'forged'});eq(t.success,true);eq(x.p.input(a.key,{}).reason,'stale_action');const f=x.p.finish(a.key);eq(f.accepted,true);eq(f.timing.success,true);eq(x.p.finish(a.key).reason,'stale_action');return f}
 let x=make('aidan'),a=plan(x);let f=timed(x,a,'attack');eq(f.events.find(e=>e.damage).damage,41);
 x=make('aidan',{profile:'weakshot',row:'back'});a=plan(x);f=timed(x,a,'weakshot');eq(f.events.find(e=>e.damage).damage,44);
 x=make('aidan',{enemySpd:50});a=plan(x);f=timed(x,a,'guard');eq(f.events.find(e=>e.damage).damage,8);
 x=make('fiona',{enemySpd:50});a=plan(x);f=timed(x,a,'evade');eq(f.events.find(e=>e.damage===0).damage,0);
 x=make('fiona',{profile:null,skills:['fiona.windbloom']});a=plan(x,'fiona.windbloom');eq(a.mode,'amplify');modes.push(a.mode);eq(a.guide.radius,.32);eq(x.p.finish(a.key).reason,'input_pending');
 const point=(i,step,pointerId=1)=>({step,pointerId,x:.5+.32*Math.cos(i*Math.PI/8),y:.5+.32*Math.sin(i*Math.PI/8)});
 eq(x.p.input(a.key,point(0,'begin')).accepted,true);eq(x.p.input(a.key,point(1,'sample',2)).reason,'pointer');eq(x.p.input(a.key,point(0,'begin')).reason,'pointer');
 for(let i=1;i<16;i++){x.set(i*50);eq(x.p.input(a.key,point(i,'sample')).accepted,true)}
 x.set(800);eq(x.p.input(a.key,point(16,'end')).success,true);f=x.p.finish(a.key);eq(f.timing.success,true);eq(f.events.find(e=>e.damage).damage,52);eq(x.p.view().units.find(u=>u.id==='fiona').mp,32);
 x=make('dancer',{profile:null,skills:['dancer.inspire'],costs:{'dancer.inspire':{key:'mp',amount:10}}});a=plan(x,'dancer.inspire',undefined);eq(a.mode,'rhythm_buff');modes.push(a.mode);eq(a.beats.length,8);eq(x.p.finish(a.key).reason,'rhythm_pending');
 for(const t of a.beats){x.set(t);eq(x.p.input(a.key,{}).accepted,true);eq(x.p.input(a.key,{}).accepted,false)}
 f=x.p.finish(a.key);eq(f.rhythm.perfect,8);eq(f.rhythm.factor,1.5);eq(Math.round(f.events.find(e=>e.status==='atk_up').magnitude*100),30);
 x=make('aidan');a=plan(x);x.set(a.closesAt+1);eq(x.p.input(a.key,{}).reason,'timeout');f=x.p.finish(a.key);eq(f.accepted,true);eq(f.timing.success,false);
 x=make('aidan',{enemyHp:1});a=plan(x);x.set(a.impactAt);eq(x.p.input(a.key,{}).success,true);eq(x.p.finish(a.key).accepted,true);eq(x.p.view().status,'victory');eq(x.p.settle().state,'handed_off');eq(x.p.settle().reason,'stale');eq(x.finish,1);eq(x.host.blocksSave,true);x.state.phase='field_menu';eq(x.host.release().accepted,true);eq(x.host.blocksSave,false);
 x=make('aidan');a=plan(x);x.lc.invalidate();x.lc.generation++;x.lose();eq(x.p.input(a.key,{}).reason,'stale');eq(x.p.finish(a.key).reason,'stale');eq(x.host.blocksSave,true);eq(x.finish,0);
 x=make('aidan');a=plan(x);x.set(a.impactAt);x.p.input(a.key,{});x.p.finish(a.key);x.set(0);eq(x.p.advance().reason,'presenter_uncertain');eq(x.p.view().reason,'stale');eq(x.host.blocksSave,true);
 // all-target choice must be omitted, not an enemy identifier.
 log(JSON.stringify({assertions:n,modes}));return {assertions:n,modes};
}
if(require.main===module){const {execFileSync}=require('node:child_process'),assert=require('node:assert/strict');const files={};for(const [p,sha] of Object.entries(BLOBS)){const bytes=execFileSync('git',['show',BASE+':'+p]);assert.equal(execFileSync('git',['hash-object','--stdin'],{input:bytes,encoding:'utf8'}).trim(),sha);files[p]=bytes.toString('utf8')}verify(files)}
module.exports={verify,BLOBS,BASE};
