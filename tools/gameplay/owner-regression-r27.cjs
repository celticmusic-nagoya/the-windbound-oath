'use strict';
// R27 isolated owner regression. Reads fixed Git objects; never edits checkout or saves.
const BASE="fcc6dc6f2759ef806e6e65029e7571eff9e2b415";
const BLOBS={
  "index.html": "205f0af5e238f80cab72eb29164bd089c37eaedf",
  "js/load-coordinator.js": "68d9ee32857cb0ad5c7fb4059a3addb904b16aa9",
  "tests/battle-field-combined-r17.test.cjs": "88e7cdf3122ad4a5f26411c44dba68747660fadf",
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
 let n=0,combined=0;
 const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const norm=p=>{const x=[];for(const s of p.split('/'))if(s==='..')x.pop();else if(s!=='.')x.push(s);return x.join('/')};
 const cache={};
 function load(p){
  if(cache[p])return cache[p].exports;
  const m={exports:{}};cache[p]=m;const dir=p.split('/').slice(0,-1).join('/');
  const req=x=>x==='node:fs'?{readFileSync:p=>files[norm(p)]}:x==='node:path'?{join:(...x)=>norm(x.join('/'))}:/field-(?:result-owner-r17|victory-r15|load-generation-r16)-patch\.cjs$/.test(x)?s=>s:load(norm(dir+'/'+x));
  new Function('module','exports','require','__dirname','console',files[p])(m,m.exports,req,dir,{log:s=>{if(/^GAMEPLAY-R17 combined assertions PASS: 81$/.test(s))combined=81;log(s)}});
  return m.exports;
 }
 const test='tests/battle-field-combined-r17.test.cjs';
 const anchor="const life=L.create({readContext:read,loadCoordinator:w.load,loading:{phase:'IDLE'},settlement});";
 eq(files[test].split(anchor).length,2);
 files={...files,[test]:files[test].replace(anchor,`let portToken=null;const life=require('../js/battle-field-runtime-host-candidate.js').create({enabled:true,readState:()=>({...read(),entryReady:true}),loadCoordinator:w.load,loading:{phase:'IDLE'},finishAttackBattle:()=>{calls++;if(fail)throw Error('owner failure');return w.finishAttackBattle()},inputPort:{acquire:t=>{if(portToken)return false;portToken=t;return true},owns:t=>portToken===t,release:t=>{if(portToken!==t)return false;portToken=null;return true}}});`)};
 load(test);eq(combined,81);
 const L=load('js/battle-field-lifecycle-candidate.js'),F=load('js/battle-field-stats-candidate.js');
 function env({enabled=true,acquire='ok',settlement='ok',release='ok'}={}){
  let state={phase:'field_battle',storyStage:15,generation:1,encounterId:'forestBat1',entryReady:true},tok=null,calls=0,releases=0;
  const load={phase:'READY',generation:0,current(g){return g===this.generation},onInvalidate(fn){this.fn=fn;return ()=>{}}},loading={phase:'IDLE'};
  const S={create:()=>({start:()=>settlement==='fail'?{accepted:false}:{accepted:true,close(){},settle:()=>({state:'handed_off',accepted:true}),begin:()=>({accepted:true}),get status(){return 'plan'}},releaseAfterOwnerReset:()=>({state:'owner_reset'})})};
  const m={exports:{}};new Function('module','require',files['js/battle-field-runtime-host-candidate.js'])(m,x=>x.includes('lifecycle')?L:x.includes('settlement')?S:F);
  const host=m.exports.create({enabled,readState:()=>({...state}),loadCoordinator:load,loading,finishAttackBattle:()=>true,inputPort:{acquire(t){calls++;if(acquire==='throw'){tok=t;throw Error('port')}if(acquire==='fail')return false;tok=t;return true},owns:t=>tok===t,release(t){releases++;if(release==='fail'||release==='once'&&releases===1)return false;if(tok!==t)return false;tok=null;return true}}});
  return{host,state,load,loading,get calls(){return calls},get releases(){return releases}};
 }
 let x=env({enabled:false});eq(x.host.start({}).reason,'entry_gate');eq(x.calls,0);eq(x.host.blocksSave,false);
 for(const [key,value] of [['storyStage',14],['encounterId','attackGob1'],['entryReady',false],['phase','other']]){x=env();x.state[key]=value;eq(x.host.start({}).reason,'entry_gate');eq(x.calls,0);eq(x.host.blocksSave,false)}
 x=env();x.loading.phase='LOADING';eq(x.host.start({}).reason,'entry_gate');eq(x.calls,0);x.loading.phase='IDLE';x.load.phase='LOADING';eq(x.host.start({}).reason,'entry_gate');eq(x.calls,0);
 x=env({acquire:'fail'});eq(x.host.start({}).reason,'input_unavailable');eq(x.host.blocksSave,false);
 x=env({acquire:'throw'});eq(x.host.start({}).reason,'entry_uncertain');eq(x.host.blocksSave,true);eq(x.host.release().reason,'reset_not_proven');x.state.phase='title';eq(x.host.release().reason,'reset_not_proven');x.state.generation++;eq(x.host.release().accepted,true);eq(x.host.blocksSave,false);
 x=env({settlement:'fail'});eq(x.host.start({}).reason,'entry_uncertain');eq(x.host.blocksSave,true);x.state.phase='field_menu';eq(x.host.release().reason,'reset_not_proven');x.state.generation++;eq(x.host.release().accepted,true);
 x=env();let s=x.host.start({});eq(s.accepted,true);eq(x.host.blocksSave,true);eq(x.host.start({}).reason,'lease_busy');eq(s.begin().accepted,true);eq(x.host.release().reason,'reset_not_proven');eq(s.settle().state,'handed_off');x.state.phase='field_menu';eq(x.host.release().accepted,true);eq(x.host.blocksSave,false);eq(x.releases,1);
 x=env({release:'fail'});s=x.host.start({});s.settle();x.state.phase='field_menu';eq(x.host.release().reason,'input_release_uncertain');eq(x.host.blocksSave,true);
 x=env({release:'once'});s=x.host.start({});s.settle();x.state.phase='field_menu';eq(x.host.release().reason,'input_release_uncertain');eq(x.host.blocksSave,true);eq(x.host.release().accepted,true);eq(x.host.blocksSave,false);eq(x.releases,2);
 x=env();s=x.host.start({});x.load.fn();x.load.generation++;eq(s.begin().reason,'lease_stale');eq(x.host.blocksSave,true);x.state.phase='title';x.state.generation++;eq(x.host.release().accepted,true);eq(x.host.blocksSave,false);
 const html=files['index.html'],a0=html.indexOf('let fieldCandidateHost=null'),b0=html.indexOf('\n',html.indexOf('\n}',html.indexOf('function readFieldCandidateRuntimeState()'))+2);
 const block=html.slice(a0,b0);
 const run=new Function(`let classes=new Set(),forestActive=false,storyStage=15,currentGoblin='forestBat1',attackBattleBusy=false,normalActs=[],resultOwner=null;const window={MossForest:{active:true,canSave:true},PrologueCombat:{generation:1},TitleScreen:{active:()=>false},BattleLoading:{busy:false},BattlePresentation:{busy:false},BattleTargetSelector:{active:false}},document={body:{classList:{contains:s=>classes.has(s)}}};${block};return {readFieldCandidateRuntimeState,fieldCandidateSaveBlocked,classes,window,set:x=>{if('host'in x)fieldCandidateHost=x.host;if('forest'in x)forestActive=x.forest;if('acts'in x)normalActs=x.acts;if('result'in x)resultOwner=x.result}}`)();
 eq(run.fieldCandidateSaveBlocked(),false);run.set({host:{blocksSave:true}});eq(run.fieldCandidateSaveBlocked(),true);run.classes.add('battleMode');run.classes.add('normalBattleMode');eq(run.readFieldCandidateRuntimeState().entryReady,true);
 run.window.BattleLoading.busy=true;eq(run.readFieldCandidateRuntimeState().entryReady,false);run.window.BattleLoading.busy=false;run.set({acts:[{}]});eq(run.readFieldCandidateRuntimeState().entryReady,false);run.set({acts:[]});run.set({result:{}});eq(run.readFieldCandidateRuntimeState().entryReady,false);run.set({result:null,forest:true});run.classes.clear();eq(run.readFieldCandidateRuntimeState().phase,'field_menu');eq(run.readFieldCandidateRuntimeState().encounterId,null);
 eq(html.split('fieldCandidateSaveBlocked()').length-1,6);
 log(JSON.stringify({combined,boundaryAssertions:n}));return {combined,boundaryAssertions:n};
}
function run(){
 const {execFileSync}=require('node:child_process'),assert=require('node:assert/strict');
 const root=execFileSync('git',['rev-parse','--show-toplevel'],{encoding:'utf8'}).trim();
 const git=(args,opts={})=>execFileSync('git',args,{cwd:root,maxBuffer:16*1024*1024,...opts});
 const files={};
 for(const [p,sha] of Object.entries(BLOBS)){const bytes=git(['show',BASE+':'+p]);assert.equal(git(['hash-object','--stdin'],{input:bytes,encoding:'utf8'}).trim(),sha,p);files[p]=bytes.toString('utf8')}
 verify(files);
}
if(require.main===module)run();
module.exports={verify,BASE,BLOBS};
