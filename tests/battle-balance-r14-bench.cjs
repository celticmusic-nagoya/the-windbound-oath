'use strict';
const fs=require('node:fs'),path=require('node:path');
function run(L,DB,gear){
 const team=['aidan','liam','fiona','dancer'],weapons={aidan:'oath_sword',liam:'scout_bow',fiona:'willow_staff',dancer:'dance_bells'};
 const enabledSkills=['aidan.issen','fiona.heal','fiona.windbloom','dancer.inspire','dancer.windstep'],costOverrides={'dancer.inspire':{key:'mp',amount:8},'dancer.windstep':{key:'mp',amount:10}};
 const scenarios={elite:[{hp:300,atk:70,def:18,spd:29,br:50},{hp:180,atk:58,def:14,spd:35,drain:.6}],boss:[{hp:650,atk:100,def:21,spd:32,br:60},{hp:230,atk:65,def:14,spd:36,drain:.6}]};
 const seedOf=i=>Math.imul(i+1,2654435761)>>>0;
 function fight(c){
  const units=[...team.map((id,i)=>{const d=DB[id],v={maxHp:d.maxHp+d.growth.hp*9,maxMp:d.maxMp+d.growth.mp*9};for(const k of ['atk','def','mag','spd'])v[k]=d[k]+d.growth[k]*9;
   for(const g of [weapons[id],'leather_cap','travel_mantle'])for(const [k,n] of Object.entries(gear[g].mods))if(k==='spd'?c.speed:c.stats)v[k]=(v[k]??0)+n;
   const old=c.carry?.find(x=>x.id===id);return {id,side:'party',row:i<2?'front':'back',level:10,joined:true,...v,hp:old?Math.min(v.maxHp,old.hp):v.maxHp,mp:old?Math.min(v.maxMp,old.mp):v.maxMp,tp:60,flags:{windDance:true}};
  }),...scenarios[c.scenario].map((x,i)=>({id:'e'+(i+1),side:'enemy',row:i?'back':'front',level:10,joined:false,hp:x.hp,maxHp:x.hp,mp:0,maxMp:0,tp:0,atk:x.atk,def:x.def,mag:0,spd:x.spd,maxBreak:x.br??0,drain:x.drain??0,flags:{enemySkills:i?[]:['enemy.burst','enemy.frenzy']}}))];
  const b=L.create({generation:'r14-'+c.seed+'-'+(c.stage??0),units,enabledSkills,costOverrides,attackProfiles:{aidan:'attack',liam:c.bow?'weakshot':'attack',fiona:null,dancer:null},defenceProfiles:{aidan:'guard',liam:'evade',fiona:'evade',dancer:'evade'},advancedRules:true,seed:c.seed});
  let rng=(c.seed^0x9e3779b9)>>>0,challenges=0,success=0,attempts=0;
  const rand=()=>{rng=(Math.imul(rng,1664525)+1013904223)>>>0;return rng/4294967296};
  const maxHp=units.filter(x=>x.side==='party').reduce((n,x)=>n+x.maxHp,0);
  for(let t=0;t<24&&b.status==='idle';t++){
   if(!b.begin().accepted)throw Error('begin');
   for(const id of b.unqueued){const a=b.read(id),es=b.units().filter(x=>x.side==='enemy'&&x.hp>0).sort((a,z)=>a.hp-z.hp),ps=b.units().filter(x=>x.side==='party'&&x.hp>0).sort((a,z)=>a.hp/a.maxHp-z.hp/z.maxHp);let skill='attack',target=es[0].id;
    if(id==='aidan'&&a.tp>=30)skill='aidan.issen';
    if(id==='fiona'&&a.mp>=8){if(ps[0].hp/ps[0].maxHp<.6){skill='fiona.heal';target=ps[0].id}else skill='fiona.windbloom'}
    if(id==='dancer'&&a.mp>=8&&!a.effects.some(x=>x.type==='atk_up')){skill='dancer.inspire';target=undefined}
    if(!b.choose(id,skill,target).accepted)throw Error('choose');
   }
   if(!b.seal().accepted)throw Error('seal');
   for(let j=0;j<=units.length&&b.status==='execute';j++){
    const a=b.advance(0);if(!a.accepted)break;
    if(a.inputMode){challenges++;if(rand()<c.rate){attempts++;const e={token:a.actionId,actorId:a.inputActor,action:a.inputMode};if(a.inputMode==='amplify'){for(let k=0;k<=32;k++)b.input({...e,pointerId:1,primary:true,at:k*40,x:.5+.32*Math.cos(k*Math.PI/16),y:.5+.32*Math.sin(k*Math.PI/16)},k===0?'begin':k===32?'end':'sample')}else if(a.inputMode==='rhythm_buff'){for(const at of a.beats)b.rhythm({...e,at})}else b.input({...e,at:a.impactAt})}}
    const f=b.finish({skip:true});if(!f.accepted)throw Error('finish '+f.reason);if(f.timing?.success||f.rhythm?.success)success++;
   }
   if(b.status==='execute')throw Error('bound');
  }
  const p=b.units().filter(x=>x.side==='party');if(success!==attempts||p.some(x=>x.hp<0||x.hp>x.maxHp||x.mp<0||x.mp>x.maxMp||x.tp<0||x.tp>100))throw Error('invariant');
  return {outcome:b.status==='idle'?'timeout':b.status,rounds:b.round,hpPct:Math.round(p.reduce((n,x)=>n+x.hp,0)/maxHp*1000)/10,mp:p.reduce((n,x)=>n+x.mp,0),ko:p.filter(x=>!x.hp).length,challenges,success,party:p.map(({id,hp,mp})=>({id,hp,mp}))};
 }
 const rows=[];
 for(const stats of [false,true])for(const speed of [false,true])for(const bow of [false,true])for(let i=0;i<12;i++){const c={stats,speed,bow,scenario:'elite',rate:0,seed:seedOf(i)};rows.push({kind:'factor',...c,...fight(c)})}
 for(const scenario of ['elite','boss'])for(const rate of [0,.25,.5,.75,1])for(let i=0;i<16;i++){const c={stats:true,speed:true,bow:true,scenario,rate,seed:seedOf(i)};rows.push({kind:'partial',...c,...fight(c)})}
 for(const rate of [0,.5,1])for(let i=0;i<12;i++){let carry;for(let stage=1;stage<=3;stage++){const c={stats:true,speed:true,bow:true,scenario:stage===3?'boss':'elite',rate,seed:seedOf(i),stage,carry};const f=fight(c);rows.push({kind:'chain',...c,carry:undefined,...f});if(f.outcome!=='victory')break;carry=f.party}}
 return rows;
}
function summarize(rows,keys){const map=new Map();for(const x of rows){const k=keys.map(y=>x[y]).join('|');if(!map.has(k))map.set(k,[]);map.get(k).push(x)}return [...map.values()].map(a=>({...Object.fromEntries(keys.map(k=>[k,a[0][k]])),n:a.length,wins:a.filter(x=>x.outcome==='victory').length,losses:a.filter(x=>x.outcome==='defeat').length,timeouts:a.filter(x=>x.outcome==='timeout').length,hp:Math.round(a.reduce((n,x)=>n+x.hpPct,0)/a.length*10)/10,mp:Math.round(a.reduce((n,x)=>n+x.mp,0)/a.length*10)/10,rounds:Math.round(a.reduce((n,x)=>n+x.rounds,0)/a.length*10)/10,actualRate:Math.round(a.reduce((n,x)=>n+x.success,0)/Math.max(1,a.reduce((n,x)=>n+x.challenges,0))*1000)/10}))}
const read=p=>fs.readFileSync(path.join(__dirname,'..',p),'utf8');const w={};new Function('window',read('js/data/equipment-data.js'))(w);const raw=read('index.html');const db=new Function(raw.slice(raw.indexOf('const CHARACTER_DB='),raw.indexOf('const SKILL_DB='))+';return CHARACTER_DB')();const rows=run(require('../js/battle-lab-candidate.js'),db,w.EquipmentData.items);console.log(JSON.stringify(rows));
