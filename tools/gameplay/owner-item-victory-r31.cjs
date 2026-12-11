'use strict';
const PINS={
  "js/battle-item-victory-candidate.js": {
    "ref": "e0a495abb598eeaf291e4a86e2b8093bcfdcf995",
    "sha": "96683fe5dda4991710b8397f26354615f1b93447"
  },
  "tools/gameplay/field-item-victory-r31-patch.cjs": {
    "ref": "e0a495abb598eeaf291e4a86e2b8093bcfdcf995",
    "sha": "d54d5f9da9dee42bbf54dbe7adffc70a79fbaac3"
  },
  "js/data/equipment-data.js": {
    "ref": "e0a495abb598eeaf291e4a86e2b8093bcfdcf995",
    "sha": "96a152192e48f1908645d66caae528acdfa0914f"
  },
  "js/data/item-data.js": {
    "ref": "e0a495abb598eeaf291e4a86e2b8093bcfdcf995",
    "sha": "3d5fb397992fa1de5b44281810c718969b7c6e02"
  },
  "js/inventory.js": {
    "ref": "e0a495abb598eeaf291e4a86e2b8093bcfdcf995",
    "sha": "0e29300f7667d8893dbb0e7d78f26ee2577b19ab"
  },
  "js/equipment.js": {
    "ref": "e0a495abb598eeaf291e4a86e2b8093bcfdcf995",
    "sha": "e1d91410aca10c2a0a41d11ff1d7a5016e862982"
  },
  "index.html": {
    "ref": "fcc6dc6f2759ef806e6e65029e7571eff9e2b415",
    "sha": "205f0af5e238f80cab72eb29164bd089c37eaedf"
  }
};

function verify(files,log=console.log){
 const load=p=>{const m={exports:{}};new Function('module','require',files[p])(m,()=>{throw Error('unexpected require')});return m.exports};
 const V=load('js/battle-item-victory-candidate.js'),patch=load('tools/gameplay/field-item-victory-r31-patch.cjs'),html=patch(files['index.html']);
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const slice=(a,b)=>{const i=html.indexOf(a),j=html.indexOf(b,i);if(i<0||j<i)throw Error('anchors');return html.slice(i,j)};
 const growth=slice('const CHARACTER_DB=','// R20 review-only'),finish=slice('function finishAttackBattle(','$(\'#attackFiona\').onclick'),consume=slice('function consumeBattleResult(','$(\'#resultContinue\').onclick=()=>false;');
 function fixture(){
  return new Function('V',[
   "const nodes=new Map(),$=id=>{if(!nodes.has(id))nodes.set(id,{style:{},classList:{add(){},remove(){}},querySelector(){return null}});return nodes.get(id)};",
   "const window={dispatchEvent(){},LoadCoordinator:{generation:0},MossForest:{monsterResult(){}}};const CustomEvent=function(){};const MossForest=window.MossForest;let battleItems={potion:4,ether:2};",
   files['js/data/equipment-data.js'],files['js/data/item-data.js'],files['js/inventory.js'],files['js/equipment.js'],
   "const EquipmentManager=window.EquipmentManager;",growth,
   "let storyStage=15,currentGoblin='forestBat2',attackBattleBusy=false,owner='candidate',phase='field_battle',loadPhase='READY',generation=1,claim=true,renderFail=false;const timers=[];const VICTORY_POSE_MS=100;function setTimeout(fn){timers.push(fn)};const PrologueCombat=window.PrologueCombat={get generation(){return generation},claimVictory(){if(!claim)return false;claim=false;return true},koAll(){}};const BattleActorState={set(){},end(){}};const document={body:{classList:{remove(){}}}};function setNormalCommandDrawer(){}function showBattleBanner(){}function hideNormalPartyBattle(){}function forestShow(){phase='field_menu';owner='legacy'};",
   finish,consume,
   "PartyManager.members.aidan.exp=40;PartyManager.join('liam');gold=50;const ctx=()=>({owner,phase,storyStage,generation,encounterId:currentGoblin,loadGeneration:window.LoadCoordinator.generation,loadPhase});",
   "const actual=window.Inventory;let take=(id,n)=>actual.take(id,n),setGold=n=>{gold=n};const itemVictory=V.create({readContext:ctx,inventory:{count:actual.count,take:(...a)=>take(...a)},partyManager:PartyManager,readBattleItems:()=>battleItems,readGold:()=>gold,writeGold:n=>setGold(n)});",
   "return {itemVictory,party:PartyManager,actual,finishAttackBattle,timers,nodes,consume:()=>consumeBattleResult(resultOwner),state:()=>({stock:{...battleItems},gold,members:JSON.parse(JSON.stringify(PartyManager.members)),phase,busy:attackBattleBusy}),mutateStock:()=>battleItems.potion--,setTake:fn=>take=fn,setGold:fn=>setGold=fn,load:()=>{window.LoadCoordinator.generation++;generation++;owner='legacy';phase='title'},replaceBag:()=>{battleItems={potion:99,ether:99}},get gold(){return gold},get generation(){return generation}};"
  ].join('\n'))(V);
 }
 const receipt=()=>({accepted:true,outcome:'victory',generation:1,encounterId:'forestBat2',token:'field:1:forestBat2',items:{initial:{potion:4,ether:2},remaining:{potion:3,ether:1},used:{potion:1,ether:1}}});
 let x=fixture(),before=x.state(),t=x.itemVictory.prepare(receipt());eq(t.accepted,true);eq(t.state,'armed');eq(x.finishAttackBattle(t),true);eq(x.state().stock,before.stock);eq(x.gold,50);eq(x.finishAttackBattle(t),false);eq(x.timers.length,1);x.timers[0]();eq(t.state,'committed');eq(x.state().stock,{potion:3,ether:1});eq(x.gold,62);eq(x.party.members.aidan.level,2);eq(x.party.members.aidan.exp,15);eq(x.party.members.fiona.exp,30);eq(x.party.members.liam.exp,30);eq(x.party.members.morwen.exp,0);eq(x.nodes.get('#resultExp').textContent,'EXP +30');eq(x.nodes.get('#resultGold').textContent,'GOLD +12');x.timers[0]();eq(x.gold,62);eq(x.state().stock,{potion:3,ether:1});eq(x.consume(),true);eq(x.state().phase,'field_menu');eq(x.consume(),false);eq(t.commit(30,12).reason,'consumed');
 x=fixture();t=x.itemVictory.prepare(receipt());eq(t.accepted,true);eq(x.itemVictory.prepare(receipt()).reason,'identity');x.mutateStock();eq(t.commit(30,12).reason,'stale_or_baseline');eq(x.gold,50);eq(x.state().stock,{potion:3,ether:2});
 x=fixture();before=x.state();t=x.itemVictory.prepare(receipt());x.setTake((id,n)=>id==='ether'?false:x.actual.take(id,n));eq(t.commit(30,12).reason,'rolled_back');eq(x.state(),before);eq(t.commit(30,12).reason,'consumed');
 x=fixture();before=x.state();t=x.itemVictory.prepare(receipt());const exp=x.party.addExp;x.party.addExp=function(n){exp.call(this,n);throw Error('growth fault')};eq(t.commit(30,12).reason,'rolled_back');eq(x.state(),before);
 x=fixture();before=x.state();t=x.itemVictory.prepare(receipt());let count=0;x.setGold(n=>{if(++count===1)throw Error('gold fault');if(n!==50)throw Error('rollback gold')});eq(t.commit(30,12).reason,'rolled_back');eq(x.state(),before);
 x=fixture();t=x.itemVictory.prepare(receipt());x.setTake((id,n)=>{x.actual.take(id,n);x.load();x.replaceBag();return true});eq(t.commit(30,12).reason,'owner_changed');eq(x.state().stock,{potion:99,ether:99});eq(t.state,'uncertain');eq(x.gold,50);
 x=fixture();t=x.itemVictory.prepare(receipt());eq(x.finishAttackBattle(t),true);x.load();x.timers[0]();eq(x.gold,50);eq(x.state().stock,{potion:4,ether:2});eq(t.commit(30,12).reason,'stale_or_baseline');
 x=fixture();t=x.itemVictory.prepare(receipt());eq(t.cancel(),true);eq(t.commit(30,12).reason,'consumed');eq(x.gold,50);
 x=fixture();let r=receipt();r.items.used.potion=2;eq(x.itemVictory.prepare(r).reason,'receipt');r=receipt();r.items.used.antidote=1;eq(x.itemVictory.prepare(r).reason,'receipt');
 x=fixture();t=x.itemVictory.prepare(receipt());eq(t.commit(31,12).reason,'stale_or_baseline');eq(x.gold,50);eq(x.state().stock,{potion:4,ether:2});
 x=fixture();eq(x.finishAttackBattle(),true);x.timers[0]();eq(x.gold,62);eq(x.state().stock,{potion:4,ether:2});eq(x.party.members.aidan.exp,15);
 log(JSON.stringify({assertions:n}));return {assertions:n};
}
if(require.main===module){const {execFileSync}=require('node:child_process'),assert=require('node:assert/strict');const files={};for(const [p,v] of Object.entries(PINS)){const b=execFileSync('git',['show',v.ref+':'+p]);assert.equal(execFileSync('git',['hash-object','--stdin'],{input:b,encoding:'utf8'}).trim(),v.sha);files[p]=b.toString('utf8')}verify(files)}
module.exports={verify,PINS};
