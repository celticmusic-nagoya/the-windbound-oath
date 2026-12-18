'use strict';
function bench(L){
 const u=(id,side,row,hp,mp,atk,def,mag,spd,extra={})=>({id,side,row,hp,maxHp:hp,mp,maxMp:mp,tp:side==='party'?60:0,atk,def,mag,spd,level:5,joined:side==='party',...extra});
 const units=[u('aidan','party','front',144,16,30,21,11,20),u('fiona','party','back',121,56,14,18,33,19),u('liam','party','front',132,26,28,14,12,32),u('dancer','party','back',116,44,15,13,25,32),u('e1','enemy','front',120,0,22,12,0,21,{maxBreak:40,flags:{enemySkills:['enemy.burst','enemy.frenzy']}}),u('e2','enemy','back',85,0,25,9,0,33,{drain:.6})];
 const rows=[];
 for(const policy of ['basic_skip','skills_skip','skills_perfect'])for(let seed=1;seed<=20;seed++){
  const b=L.create({generation:'bench'+seed,units,enabledSkills:['aidan.issen','fiona.heal','fiona.windbloom','dancer.inspire','dancer.windstep'],costOverrides:{'dancer.inspire':{key:'mp',amount:8},'dancer.windstep':{key:'mp',amount:10}},attackProfiles:{aidan:'attack',fiona:null,liam:'weakshot',dancer:null},defenceProfiles:{aidan:'guard',fiona:'evade',liam:'evade',dancer:'evade'},advancedRules:true,seed});
  for(let round=0;round<20&&b.status==='idle';round++){
   if(!b.begin().accepted)throw Error('begin');
   for(const id of b.unqueued){const a=b.read(id),enemies=b.units().filter(x=>x.side==='enemy'&&x.hp>0),allies=b.units().filter(x=>x.side==='party'&&x.hp>0).sort((a,c)=>a.hp/a.maxHp-c.hp/c.maxHp);let skill='attack',target=enemies[0].id;
    if(policy!=='basic_skip'){if(id==='aidan'&&a.tp>=30)skill='aidan.issen';if(id==='fiona'&&a.mp>=8){if(allies[0].hp/allies[0].maxHp<.55){skill='fiona.heal';target=allies[0].id}else skill='fiona.windbloom'}if(id==='dancer'&&a.mp>=8&&!a.effects.some(x=>x.type==='atk_up')){skill='dancer.inspire';target=undefined}}
    if(!b.choose(id,skill,target).accepted)throw Error('choose '+id+' '+skill);
   }
   if(!b.seal().accepted)throw Error('seal');
   for(let i=0;i<12&&b.status==='execute';i++){const a=b.advance(0);if(!a.accepted)break;
    if(policy==='skills_perfect'&&a.inputMode){const input={token:a.actionId,actorId:a.inputActor,action:a.inputMode};if(a.inputMode==='amplify'){for(let j=0;j<=32;j++)b.input({...input,pointerId:1,primary:true,at:j*40,x:.5+.32*Math.cos(j*Math.PI/16),y:.5+.32*Math.sin(j*Math.PI/16)},j===0?'begin':j===32?'end':'sample')}else if(a.inputMode==='rhythm_buff'){for(const at of a.beats)b.rhythm({...input,at})}else b.input({...input,at:a.impactAt});}
    const f=b.finish({skip:true});if(!f.accepted)throw Error('finish '+f.reason);
   }
   if(b.status==='execute')throw Error('round bound');
  }
  const p=b.units().filter(x=>x.side==='party');rows.push({policy,seed,outcome:b.status,rounds:b.round,hp:p.reduce((n,x)=>n+x.hp,0),mp:p.reduce((n,x)=>n+x.mp,0)});
 }
 return rows;
}
const rows=bench(require('../js/battle-lab-candidate.js'));
if(rows.length!==60||rows.some(r=>!['victory','defeat','idle'].includes(r.outcome)))throw Error('bench invariant');
console.log(JSON.stringify(rows,null,2));
