'use strict';
const PINS={
  "js/battle-field-defeat-candidate.js": {
    "ref": "dc5899f4b67662194796bc86172ea396e4e3ab37",
    "sha": "79160d9d7e12598b59ec810e1fd84823c941b57e"
  },
  "js/gameover-policy.js": {
    "ref": "fcc6dc6f2759ef806e6e65029e7571eff9e2b415",
    "sha": "70b605bc17d02acc32e649d07742c1f41fc50f7c"
  },
  "js/gameover-screen.js": {
    "ref": "fcc6dc6f2759ef806e6e65029e7571eff9e2b415",
    "sha": "b075837785699af77196bf83ce77b485234c3058"
  },
  "js/title-screen.js": {
    "ref": "fcc6dc6f2759ef806e6e65029e7571eff9e2b415",
    "sha": "b2c222b2fbfa0b2dfe11f3ad5cd49728008adc0d"
  },
  "index.html": {
    "ref": "fcc6dc6f2759ef806e6e65029e7571eff9e2b415",
    "sha": "205f0af5e238f80cab72eb29164bd089c37eaedf"
  }
};

async function verify(files,log=console.log){
 const m={exports:{}};new Function('module',files['js/battle-field-defeat-candidate.js'])(m);const D=m.exports;
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const title=files['js/title-screen.js'],start=title.indexOf('function returnToTitle('),end=title.indexOf(' window.TitleScreen=',start);
 if(start<0||end<start)throw Error('title anchors');
 // Minimal deterministic URL test double for the only methods used by returnToTitle.
 class FixtureURL{constructor(href){const [raw,hash='']=href.split('#'),[base,query='']=raw.split('?');this.base=base;this.hash=hash?'#'+hash:'';this.params=new Map(query.split('&').filter(Boolean).map(s=>s.split('=')));this.searchParams={delete:k=>this.params.delete(k)}}get href(){return this.base+(this.params.size?'?'+[...this.params].map(x=>x.join('=')).join('&'):'')+this.hash}}
 function fixture(){
  const calls=[],store=new Map(),buttons=['retry','continue','load','title'].map(action=>({dataset:{action},disabled:false,focus(){},closest(){return this}}));
  const status={textContent:''},listeners={};let removed=0,locks=0,fail=false;
  const overlay={setAttribute(){},querySelector(s){return s==='[role=status]'?status:buttons.find(b=>s.includes('='+b.dataset.action))??buttons.find(b=>!b.disabled)},querySelectorAll(s){return s.includes(':not')?buttons.filter(b=>!b.disabled):buttons},addEventListener(k,fn){listeners[k]=fn},remove(){removed++}};
  const document={activeElement:null,createElement:()=>overlay,body:{append(){}}},window={location:{href:'https://example.invalid/game?title=0&legacyVillage=1#battle',assign(u){if(fail)throw Error('navigation');calls.push(u)}}};
  const sessionStorage={setItem(k,v){store.set(k,v)},removeItem(k){store.delete(k)}};
  const api=new Function('window','document','sessionStorage','URL',files['js/gameover-policy.js']+'\n'+files['js/gameover-screen.js']+'\n'+title.slice(start,end)+'\nreturn {policy:window.GameOverPolicy,screen:window.GameOverScreen,title:{returnToTitle}}')(window,document,sessionStorage,FixtureURL);
  const c={owner:'candidate',phase:'field_battle',storyStage:15,generation:1,encounterId:'forestBat1',loadGeneration:3,loadPhase:'READY'};
  const port=D.create({...api,readContext:()=>({...c}),lockBattle(){locks++;return true}});
  const click=async action=>{listeners.click({target:buttons.find(b=>b.dataset.action===action)});await Promise.resolve();await Promise.resolve()};
  return {port,c,api,click,calls,store,buttons,status,get removed(){return removed},get locks(){return locks},fail:v=>fail=v};
 }
 const receipt=()=>({accepted:true,outcome:'defeat',generation:1,encounterId:'forestBat1',token:'field:1:forestBat1',party:[{id:'aidan',hp:0},{id:'fiona',hp:0}]});
 let x=fixture(),r=receipt();r.party[1].hp=1;eq(x.port.dispatch(r),false);eq(x.locks,0);r=receipt();r.generation=0;eq(x.port.dispatch(r),false);eq(x.port.dispatch(receipt()),true);eq(x.api.screen.active,true);eq(x.locks,1);eq(x.buttons.slice(0,2).map(b=>b.disabled),[true,true]);eq(x.port.dispatch(receipt()),false);await x.click('retry');await x.click('continue');eq(x.calls.length,0);await x.click('load');eq(x.calls.length,1);eq(x.store.get('two_gameover_open_load'),'1');eq(x.calls[0],'https://example.invalid/game');eq(x.api.screen.active,false);eq(x.removed,1);
 x=fixture();eq(x.port.dispatch(receipt()),true);await x.click('title');eq(x.store.has('two_gameover_open_load'),false);eq(x.calls.length,1);
 x=fixture();eq(x.port.dispatch(receipt()),true);x.fail(true);await x.click('load');eq(x.api.screen.active,true);eq(x.calls.length,0);eq(x.buttons.slice(0,2).map(b=>b.disabled),[true,true]);eq(x.status.textContent.includes('処理を完了'),true);x.fail(false);await x.click('title');eq(x.calls.length,1);eq(x.store.has('two_gameover_open_load'),false);
 x=fixture();eq(x.port.dispatch(receipt()),true);x.c.loadGeneration++;await x.click('load');eq(x.calls.length,0);eq(x.api.screen.active,true);
 const html=files['index.html'];const extract=(a,b)=>{const i=html.indexOf(a),j=html.indexOf(b,i);if(i<0||j<i)throw Error('index anchors');return html.slice(i,j)};
 const guard=extract('function fieldCandidateSaveBlocked()','function readFieldCandidateRuntimeState()');
 const save=extract('function saveGrowthData(','function restoreContinueLegacy(');
 const erase=extract('function eraseGrowthData()',"$('#menuOpen').onclick");
 const del=extract('erase.onclick=()=>{','};grid.append(erase)')+'};';
 const copy=extract('importButton.onclick=()=>{','};body.append(importButton)')+'};';
 const probe=extract('function inspectHiddenCheckpointField()','function serializeCheckpointGrowthData()');
 const g=new Function([
 'let fieldCandidateHost={blocksSave:true},selectedSaveSlot=1,rildeReturnActive=false,forestActive=false,storyStage=15,writes=0,reads=0,notices=0,confirms=0;',
 'const window={BattleLoading:{canSave:true},confirm(){confirms++;return true}},LoadCoordinator={canSave:true},MossForest={canSave:true},document={body:{classList:{contains(){return false}}}},SAVE_KEY="legacy",localStorage={removeItem(){writes++}},$=()=>null,notice=()=>notices++,renderSystemTab=()=>{},serializeCheckpointGrowthData=()=>{reads++;return "{}"},SaveSlots={read:()=>null,save(){writes++},remove(){writes++},legacy(){reads++;return "{}"},list:()=>[{slot:2,occupied:false,corrupt:false}]},SaveContinue={inspect:()=>({ok:true})},info={slot:1},erase={},importButton={};',
 guard,save,erase,del,copy,probe,
 'return {save:()=>saveGrowthData(1),erase:eraseGrowthData,del:()=>erase.onclick(),copy:()=>importButton.onclick(),probe:inspectHiddenCheckpointField,unlock:()=>fieldCandidateHost.blocksSave=false,counts:()=>({writes,reads,notices,confirms})};'
 ].join('\n'))();
 g.save();g.erase();g.del();g.copy();eq(g.probe().ok,false);eq(g.counts(),{writes:0,reads:0,notices:4,confirms:0});
 g.unlock();eq(g.save(),true);g.erase();g.del();g.copy();eq(g.counts(),{writes:4,reads:2,notices:4,confirms:2});
 log(JSON.stringify({assertions:n}));return {assertions:n};
}
if(require.main===module){const {execFileSync}=require('node:child_process'),assert=require('node:assert/strict');const files={};for(const [p,v] of Object.entries(PINS)){const b=execFileSync('git',['show',v.ref+':'+p]);assert.equal(execFileSync('git',['hash-object','--stdin'],{input:b,encoding:'utf8'}).trim(),v.sha);files[p]=b.toString('utf8')}verify(files).catch(e=>{console.error(e);process.exitCode=1})}
module.exports={verify,PINS};
