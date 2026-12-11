'use strict';
// Explicit review-only source transformer; exact anchors, no direct working tree writes.
function patchFieldSources(files){
 'use strict';
 const out={...files};
 const edit=(path,a,b,count=1)=>{const s=out[path];if(typeof s!=='string'||s.split(a).length-1!==count)throw Error('anchor mismatch '+path+' '+a);out[path]=s.split(a).join(b)};
 const idx='index.html',combat='js/prologue-combat.js',targets='js/battle-action-targets.js',actors='js/battle-actor-state.js';
 edit(idx,'function showNormalPartyBattle(){','let normalFieldStats=null;\nfunction normalFieldCap(id,key){return normalFieldStats?.cap(id,key)??(key===\'maxMp\'?30:id===\'aidan\'?100:90)}\nfunction normalFieldPercent(id,key,value){return Math.max(0,Math.min(100,value*100/Math.max(1,normalFieldCap(id,key))))}\nfunction showNormalPartyBattle(){');
 edit(idx,"normalActor='aidan';normalFHP=90;normalFMP=30;normalActs=[];","normalActor='aidan';normalFHP=normalFieldCap('fiona','maxHp');normalFMP=normalFieldCap('fiona','maxMp');normalActs=[];");
 edit(idx,'currentGoblin=id;gghp=hp;aahp=100;','normalFieldStats=window.BattleFieldStats?.snapshot(id,storyStage,charStats)??null;\n currentGoblin=id;gghp=hp;aahp=normalFieldCap(\'aidan\',\'maxHp\');');
 edit(idx,"Math.max(0,aahp)+'%'","normalFieldPercent('aidan','maxHp',Math.max(0,aahp))+'%'",3);
 edit(idx,"Math.max(0,normalFHP/90*100)+'%'","normalFieldPercent('fiona','maxHp',Math.max(0,normalFHP))+'%'",2);
 edit(idx,"Math.max(0,normalFMP/30*100)+'%'","normalFieldPercent('fiona','maxMp',Math.max(0,normalFMP))+'%'");
 edit(idx,"[[a,aahp],[f,normalFHP/90*100]","[[a,normalFieldPercent('aidan','maxHp',Math.max(0,aahp))],[f,normalFieldPercent('fiona','maxHp',Math.max(0,normalFHP))]");
 edit(idx,'HP ${Math.max(0,aahp)} / 100','HP ${Math.max(0,aahp)} / ${normalFieldCap(\'aidan\',\'maxHp\')}',2);
 edit(idx,'HP ${Math.max(0,normalFHP)} / 90','HP ${Math.max(0,normalFHP)} / ${normalFieldCap(\'fiona\',\'maxHp\')}');
 edit(idx,'<script src="js/prologue-combat.js?v=20261027rematch"></script>','<script src="js/battle-field-stats-candidate.js"></script>\n<script src="js/prologue-combat.js?v=20261027rematch"></script>');
 edit(combat,'Math.min(30,normalFMP+n)','Math.min(normalFieldCap(\'fiona\',\'maxMp\'),normalFMP+n)');
 edit(combat,'Math.min(100,aahp+42)','Math.min(normalFieldCap(\'aidan\',\'maxHp\'),aahp+42)');
 edit(combat,'Math.min(90,normalFHP+42)','Math.min(normalFieldCap(\'fiona\',\'maxHp\'),normalFHP+42)');
 edit(combat,"let n=who==='aidan'?(a.kind==='skill'?55:34):20;","let n=who==='aidan'?(a.kind==='skill'?55:34):20;\n  if(normalFieldStats?.active)n=normalFieldStats.physical(who,n);");
 edit(combat,"max=b==='normal'?90:105","max=b==='normal'?normalFieldCap('fiona','maxHp'):105");
 edit(combat,"normalFHP/90<aahp/100","normalFHP/normalFieldCap('fiona','maxHp')<aahp/normalFieldCap('aidan','maxHp')");
 edit(combat,"let n=BattleStatus.damage(b,e.id,target,Math.round(e.atk/2*(hits===2?.6:1)));","let raw=Math.round(e.atk/2*(hits===2?.6:1));\n   if(normalFieldStats?.active)raw=normalFieldStats.incoming(target,raw);\n   let n=BattleStatus.damage(b,e.id,target,raw);");
 edit(combat,"aahp=Math.max(35,aahp);normalFHP=Math.max(32,normalFHP)","aahp=Math.min(normalFieldCap('aidan','maxHp'),Math.max(35,aahp));normalFHP=Math.min(normalFieldCap('fiona','maxHp'),Math.max(32,normalFHP))");
 edit(combat,"charStats('fiona').mag*2","(b==='normal'&&normalFieldStats?.active?normalFieldStats.mag('fiona'):charStats('fiona').mag)*2");
 edit(targets,"Math.min(100,aahp+45)","Math.min(normalFieldCap('aidan','maxHp'),aahp+45)");
 edit(targets,"Math.min(90,normalFHP+45)","Math.min(normalFieldCap('fiona','maxHp'),normalFHP+45)");
 edit(targets,"Math.min(30,normalFMP+12)","Math.min(normalFieldCap('fiona','maxMp'),normalFMP+12)");
 edit(actors,'[aahp, 100]',"[aahp, normalFieldCap('aidan','maxHp')]");
 edit(actors,'[normalFHP, 90]',"[normalFHP, normalFieldCap('fiona','maxHp')]");
 return out;
}
module.exports=patchFieldSources;
