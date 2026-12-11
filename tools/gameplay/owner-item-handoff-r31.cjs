'use strict';
const BASE="609af2025aa3162ddf2e040ec214eb43c9772b93";
const BLOBS={
  "js/battle-field-loadout-candidate.js": "a686370ba3fa064de25d26cbbaf7547ef40b80ed",
  "js/battle-field-presenter-candidate.js": "c85b397219825dcb2212c4691b1eae10a10ad934",
  "js/battle-field-runtime-host-candidate.js": "a121d86cbd22ca80a385cc679e04801a594a73ad",
  "js/battle-field-lifecycle-candidate.js": "0c256822023b25eb8f0da66c7a3096b8a5f6ed13",
  "js/battle-field-settlement-candidate.js": "af56ba997827e3035d4b5cd705fdcf4c6c4f6d39",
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
  "js/battle-item-victory-candidate.js": "96683fe5dda4991710b8397f26354615f1b93447"
};

function verify(files,log=console.log){
 const cache={};
 function load(p){
  if(cache[p])return cache[p].exports;
  const m={exports:{}};cache[p]=m;
  new Function('module','exports','require',files[p])(m,m.exports,x=>load('js/'+x.slice(2)));
  return m.exports;
 }
 const H=load('js/battle-field-runtime-host-candidate.js'),P=load('js/battle-field-presenter-candidate.js'),L=load('js/battle-field-loadout-candidate.js'),V=load('js/battle-item-victory-candidate.js');
 let n=0;
 const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 function fixture({stock={potion:1,ether:1,antidote:1},enemyHp=500,enemyAtk=20,enemySpd=40,enableItems=true,dispatchMode='none'}={}){
  const active=['aidan','fiona'],members={aidan:{joined:true,level:5},fiona:{joined:true,level:5}};
  const inventory={count:id=>stock[id]??0,serialize:()=>({key:{},gear:{},claimed:[]})};
  const equipment={serialize:()=>({v:1,state:{}}),attackProfiles:ids=>Object.fromEntries(ids.map(id=>[id,null]))};
  const l=L.prepare({partyManager:{active,members},rows:{aidan:'front',fiona:'back'},charStats:()=>({maxHp:100,maxMp:40,atk:30,def:10,mag:20,spd:30,cri:0}),equipment,inventory,rollbackCatalog:{},enabledSkills:['fiona.windbloom'],enableItems});
  eq(l.accepted,true);
  let time=0,owner=null,awards=0,gold=50,ticket=null;
  const state={phase:'field_battle',storyStage:15,generation:1,encounterId:'forestBat1',entryReady:true};
  const lc={phase:'READY',generation:0,current(g){return g===this.generation},onInvalidate(fn){this.invalidate=fn;return ()=>{}}};
  const port={acquire:t=>{if(owner)return false;owner=t;return true},owns:t=>owner===t,release:t=>{if(owner!==t)return false;owner=null;return true}};
  const party={members,expToNext:()=>55,addExp(n){for(const m of Object.values(members))m.exp+=n;return []}};for(const m of Object.values(members))m.exp=0;
  const tx=V.create({readContext:()=>({...state,owner:owner?'candidate':'legacy',loadGeneration:lc.generation,loadPhase:lc.phase}),inventory:{...inventory,take(id,n){if(stock[id]<n)return false;stock[id]-=n;return true}},partyManager:party,readBattleItems:()=>stock,readGold:()=>gold,writeGold:n=>{gold=n}});
  const itemVictory=dispatchMode==='none'?null:dispatchMode==='prepare_only'?tx:{prepare:tx.prepare,dispatch(t){ticket=t;return dispatchMode!=='reject'}};
  const host=H.create({itemVictory,enabled:true,readState:()=>({...state}),loadCoordinator:lc,loading:{phase:'IDLE'},finishAttackBattle:()=>{awards++;return true},inputPort:port});
  const combat={generation:1,enemies:{normal:[{id:'normal_enemy_0',type:'forest_bat',hp:enemyHp,maxHp:enemyHp,atk:enemyAtk,def:10,spd:enemySpd}]}};
  const session=host.start({...l.options,combat});eq(session.accepted,true);
  const p=P.create({session,clock:()=>time,isCurrent:()=>owner!==null&&l.current()&&lc.phase==='READY'&&state.phase==='field_battle'});
  return {p,host,l,session,stock,state,lc,set:t=>time=t,get awards(){return awards},get ticket(){return ticket},get gold(){return gold},party};
 }
 function begin(x){eq(x.p.begin().accepted,true);return x.p.view().commandKey}
 function choose(x,k,id,skill,target){eq(x.p.choose(k,id,skill,target).accepted,true)}
 function seal(x,k){eq(x.p.seal(k).accepted,true)}
 function next(x){const r=x.p.advance();eq(r.accepted,true);return r.action}
 function finish(x,a){const r=x.p.finish(a.key,{skip:true});eq(r.accepted,true);return r}
 function unit(x,id){return x.p.view().units.find(u=>u.id===id)}
 function receipt(x){return x.p.view().items}
 let x=fixture(),k=begin(x);
 eq(x.p.view().actors[0].commands.some(c=>c.id==='item.potion'&&c.available),true);
 eq(x.p.targets(k,'aidan','item.ether'),['fiona']);
 eq(x.p.choose(k,'aidan','item.ether','aidan').accepted,false);
 eq(x.p.choose(k,'aidan','item.antidote','aidan').accepted,false);
 choose(x,k,'aidan','item.potion','aidan');
 eq(x.p.view().actors.find(a=>a.id==='fiona').commands.find(c=>c.id==='item.potion').available,false);
 eq(x.p.choose(k,'fiona','item.potion','fiona').accepted,false);
 eq(receipt(x).remaining.potion,1);
 choose(x,k,'fiona','fiona.windbloom','normal_enemy_0');seal(x,k);
 let a=next(x);eq(a.actorId,'normal_enemy_0');finish(x,a);eq(unit(x,'aidan').hp,80);
 a=next(x);eq(a.skillId,'item.potion');let f=finish(x,a);
 eq(f.events[0],{target:'aidan',item:'potion',heal:20});eq(unit(x,'aidan').hp,100);
 eq(receipt(x).used.potion,1);eq(receipt(x).remaining.potion,0);eq(x.p.finish(a.key).reason,'stale_action');eq(x.stock.potion,1);
 a=next(x);finish(x,a);eq(unit(x,'fiona').mp,32);eq(x.p.advance().reason,'round_complete');
 k=begin(x);choose(x,k,'aidan','item.ether','fiona');choose(x,k,'fiona','attack','normal_enemy_0');seal(x,k);
 a=next(x);finish(x,a);a=next(x);f=finish(x,a);
 eq(f.events[0],{target:'fiona',item:'ether',mpGain:8});eq(unit(x,'fiona').mp,40);eq(receipt(x).used,{potion:1,ether:1});eq(x.stock.ether,1);
 x=fixture({enableItems:false});k=begin(x);eq(x.p.view().actors[0].commands.some(c=>c.id.startsWith('item.')),false);eq(x.p.choose(k,'aidan','item.potion','aidan').accepted,false);
 x=fixture({enemyAtk:1000});k=begin(x);choose(x,k,'aidan','item.potion','fiona');choose(x,k,'fiona','attack','normal_enemy_0');seal(x,k);
 a=next(x);finish(x,a);eq(unit(x,'aidan').hp,0);a=next(x);eq(a.actorId,'fiona');finish(x,a);
 eq(x.p.advance().reason,'round_complete');eq(receipt(x).used.potion,0);k=begin(x);eq(x.p.view().actors[0].commands.find(c=>c.id==='item.potion').available,true);
 x=fixture({enemyHp:1,enemySpd:1});k=begin(x);choose(x,k,'aidan','item.potion','aidan');choose(x,k,'fiona','attack','normal_enemy_0');seal(x,k);
 a=next(x);finish(x,a);eq(receipt(x).used.potion,1);a=next(x);finish(x,a);eq(x.p.view().status,'victory');
 const r=x.p.settle();eq(r.state,'handoff_uncertain');eq(r.reason,'item_commit_pending');eq(r.items.used.potion,1);eq(x.awards,0);eq(x.stock.potion,1);eq(x.host.blocksSave,true);eq(x.p.settle().reason,'stale');x.state.phase='title';x.state.generation++;eq(x.host.release().accepted,true);
 x=fixture();k=begin(x);choose(x,k,'aidan','item.potion','aidan');x.lc.invalidate();x.lc.generation++;x.lc.phase='LOADING';eq(x.p.seal(k).reason,'stale');eq(x.stock.potion,1);eq(x.awards,0);eq(x.host.blocksSave,true);

 function itemWin(mode){const x=fixture({enemyHp:1,enemySpd:1,dispatchMode:mode});const k=begin(x);choose(x,k,'aidan','item.potion','aidan');choose(x,k,'fiona','attack','normal_enemy_0');seal(x,k);let a=next(x);finish(x,a);a=next(x);finish(x,a);eq(x.p.view().status,'victory');return x}
 x=itemWin('prepare_only');eq(x.p.settle().reason,'item_commit_pending');eq(x.awards,0);eq(x.stock.potion,1);
 x=itemWin('reject');eq(x.p.settle().reason,'item_dispatch_unconfirmed');eq(x.ticket.state,'cancelled');eq(x.ticket.commit(15,6).reason,'consumed');eq(x.awards,0);eq(x.stock.potion,1);
 x=itemWin('accept');eq(x.p.settle().state,'handed_off');eq(x.ticket.state,'armed');eq(x.awards,0);eq(x.stock.potion,1);eq(x.host.blocksSave,true);
 x.state.phase='field_menu';eq(x.host.release().reason,'return_not_proven');x.state.phase='field_battle';
 eq(x.ticket.commit(15,6).accepted,true);eq(x.ticket.state,'committed');eq(x.stock.potion,0);eq(x.gold,56);eq(x.party.members.aidan.exp,15);eq(x.ticket.commit(15,6).reason,'consumed');eq(x.p.settle().reason,'stale');x.state.phase='field_menu';eq(x.host.release().accepted,true);eq(x.host.blocksSave,false);
 x=itemWin('accept');eq(x.p.settle().state,'handed_off');x.lc.invalidate();x.lc.generation++;x.state.generation++;x.state.phase='title';eq(x.ticket.commit(15,6).reason,'stale_or_baseline');eq(x.stock.potion,1);eq(x.gold,50);eq(x.host.release().accepted,true);
 log(JSON.stringify({assertions:n}));return {assertions:n};
}
if(require.main===module){
 const {execFileSync}=require('node:child_process'),assert=require('node:assert/strict');const files={};
 for(const [p,sha] of Object.entries(BLOBS)){const b=execFileSync('git',['show',BASE+':'+p]);assert.equal(execFileSync('git',['hash-object','--stdin'],{input:b,encoding:'utf8'}).trim(),sha);files[p]=b.toString('utf8')}
 verify(files);
}
module.exports={verify,BLOBS,BASE};
