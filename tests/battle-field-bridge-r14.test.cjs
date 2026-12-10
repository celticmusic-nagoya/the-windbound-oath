'use strict';
const fs=require('node:fs'),path=require('node:path');
function verify(B,src){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,n}));n++};
 const idx=src[4],combat=src[5];const chars=idx.slice(idx.indexOf('const CHARACTER_DB='),idx.indexOf('function showBattleResult('));const stats=combat.slice(combat.indexOf('const stats=Object.freeze'),combat.indexOf('let generation='));const buff=combat.slice(combat.indexOf('const FIELD_BUFF='),combat.indexOf('let fieldFight='));
 const world=new Function(`let battleItems={};const window={dispatchEvent(){}};const CustomEvent=function(){};let Inventory,EquipmentManager;\n${src[0]}\n${src[1]}\n${src[2]}\nInventory=window.Inventory;\n${src[3]}\nEquipmentManager=window.EquipmentManager;\n${chars}\n${stats}\n${buff}\nreturn {partyManager:PartyManager,charStats,equipment:EquipmentManager,Inventory,stats,FIELD_BUFF};`)();
 const {partyManager,charStats,equipment,Inventory}=world;partyManager.members.aidan.level=10;partyManager.members.fiona.level=10;partyManager.join('liam');partyManager.members.liam.level=10;partyManager.join('dancer');partyManager.members.dancer.level=10;partyManager.setActive(['aidan','liam','fiona','dancer']);partyManager.support.joined=true;
 equipment.load({v:1,state:{aidan:{weapon:'oath_sword'},liam:{weapon:'scout_bow'},fiona:{weapon:'willow_staff'},dancer:{weapon:'dance_bells'}}});
 const type='forest_bat',st=world.stats[type],f=world.FIELD_BUFF[type],hp=Math.round(st.hp*f.hp);
 const combatObj={generation:7,enemies:{normal:[{id:'normal_enemy_0',type,...st,hp,maxHp:hp,atk:Math.round(st.atk*f.atk),def:+(st.def*f.def).toFixed(1)}]}};
 let ctx={encounterId:'forestBat1',storyStage:15,generation:7,phase:'field_battle'};
 const opts={encounterId:ctx.encounterId,storyStage:15,partyManager,charStats,equipment,combat:combatObj,readContext:()=>ctx,enabledSkills:['fiona.windbloom','dancer.inspire'],costOverrides:{'dancer.inspire':{key:'mp',amount:8}},windDance:true};
 const original=JSON.stringify([partyManager,equipment.serialize(),Inventory.serialize(),combatObj]);
 eq(B.prepare({...opts,storyStage:14}).reason,'legacy_only');eq(B.prepare({...opts,encounterId:'attackGob1'}).reason,'legacy_only');eq(B.prepare({...opts,encounterId:'fieldGob1'}).reason,'context');
 let b=B.prepare(opts);eq(b.accepted,true);eq(b.roster.support,true);eq(b.roster.active,['aidan','liam','fiona','dancer']);eq(b.read('fiona').maxMp,charStats('fiona').maxMp);eq(b.read('normal_enemy_0').hp,91);eq(b.read('normal_enemy_0').drain,.6);eq(b.receipt().reason,'not_terminal_or_issued');
 b.begin();for(const id of b.unqueued)eq(b.choose(id,id==='fiona'?'fiona.windbloom':'attack','normal_enemy_0').accepted,true);eq(b.seal().accepted,true);let observedBow=false;for(let i=0;i<8&&b.status==='execute';i++){const a=b.advance(0);if(!a.accepted)break;if(a.actorId==='liam')observedBow=a.inputMode==='weakshot';eq(b.finish({skip:true}).accepted,true)}
 eq(observedBow,true);eq(b.status,'victory');const receipt=b.receipt();eq(receipt.accepted,true);eq(receipt.outcome,'victory');eq(receipt.enemies[0].hp,0);eq(b.receipt().reason,'not_terminal_or_issued');eq(JSON.stringify([partyManager,equipment.serialize(),Inventory.serialize(),combatObj]),original);
 b=B.prepare(opts);b.begin();ctx={...ctx,generation:8};eq(b.choose('aidan','attack','normal_enemy_0').reason,'stale_context');eq(b.status,'closed');eq(b.receipt().reason,'stale_context');ctx={...ctx,generation:7};eq(B.prepare({...opts,combat:{...combatObj,enemies:{normal:[]}}}).reason,'enemy_roster');eq(B.prepare({...opts,combat:{...combatObj,enemies:{normal:[{...combatObj.enemies.normal[0],hp:1}]}}}).reason,'enemy_roster');
 return n;
}
const src=["js/data/equipment-data.js","js/data/item-data.js","js/inventory.js","js/equipment.js","index.html","js/prologue-combat.js"].map(p=>fs.readFileSync(path.join(__dirname,'..',p),'utf8'));
console.log('GAMEPLAY-R14 field bridge assertions PASS: '+verify(require('../js/battle-field-bridge-candidate.js'),src));
