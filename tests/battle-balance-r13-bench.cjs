'use strict';
const fs=require('node:fs'),path=require('node:path');
function run(L,DB,gear){
 const teams={balanced:['aidan','liam','fiona','dancer'],tank:['aidan','dwarf','fiona','dancer'],magic:['aidan','dwarf','fiona','morwen'],offence:['aidan','liam','morwen','dancer']};
 const weapons={aidan:'oath_sword',fiona:'willow_staff',liam:'scout_bow',dwarf:'guard_hammer_shield',morwen:'rune_focus',dancer:'dance_bells'};
 const scenarios={normal:[{hp:150,atk:28,def:12,spd:21,br:40},{hp:110,atk:28,def:9,spd:33,drain:.6}],elite:[{hp:300,atk:70,def:18,spd:29,br:50},{hp:180,atk:58,def:14,spd:35,drain:.6}],boss:[{hp:650,atk:100,def:21,spd:32,br:60},{hp:230,atk:65,def:14,spd:36,drain:.6}]};
 const costs={'dancer.inspire':{key:'mp',amount:8},'dancer.windstep':{key:'mp',amount:10},'dwarf.taunt':{key:'mp',amount:3},'dwarf.cover':{key:'mp',amount:4},'dwarf.shieldbash':{key:'tp',amount:15},'morwen.shadowbolt':{key:'mp',amount:8},'morwen.runeflare':{key:'mp',amount:10},'morwen.abyss':{key:'mp',amount:16}};
 const enabled=['aidan.issen','aidan.windcut','fiona.heal','fiona.windbloom','fiona.leafheal','fiona.windblessing','fiona.winddance',...Object.keys(costs)];
 function fixture(team,level,equipped,scenario){
  const allies=teams[team].map((id,i)=>{const d=DB[id],v={maxHp:d.maxHp+d.growth.hp*(level-1),maxMp:d.maxMp+d.growth.mp*(level-1)};for(const k of ['atk','def','mag','spd'])v[k]=d[k]+d.growth[k]*(level-1);
   if(equipped)for(const g of [weapons[id],'leather_cap','travel_mantle'])for(const [k,n] of Object.entries(gear[g].mods))v[k]=(v[k]??0)+n;
   return {id,side:'party',row:i<2?'front':'back',level,joined:true,...v,hp:v.maxHp,mp:v.maxMp,tp:60,flags:{windDance:true}};
  });return [...allies,...scenarios[scenario].map((x,i)=>({id:'e'+(i+1),side:'enemy',row:i?'back':'front',level,joined:false,hp:x.hp,maxHp:x.hp,mp:0,maxMp:0,tp:0,atk:x.atk,def:x.def,mag:0,spd:x.spd,maxBreak:x.br??0,drain:x.drain??0,flags:{enemySkills:i?[]:['enemy.burst','enemy.frenzy']}}))];
 }
 const rows=[];
 for(const scenario of Object.keys(scenarios))for(const team of Object.keys(teams))for(const policy of ['basic','skills','perfect'])for(let i=0;i<12;i++){
  const level=10,equipped=true,seed=(Math.imul(i+1,2654435761)>>>0),units=fixture(team,level,equipped,scenario);
  rows.push(fight(L,{team,level,equipped,scenario,policy,seed,units,enabled,costs}));
 }
 for(const level of [5,10,14])for(const equipped of [false,true])for(const policy of ['skills','perfect'])for(let i=0;i<12;i++){
  const team='balanced',scenario='elite',seed=(Math.imul(i+1,2654435761)>>>0),units=fixture(team,level,equipped,scenario);
  rows.push(fight(L,{team,level,equipped,scenario,policy,seed,units,enabled,costs,progression:true}));
 }
 return {rows,scenarios,teams};
 function fight(L,c){
  const {team,level,equipped,scenario,policy,seed,units,enabled,costs,progression=false}=c;
  const b=L.create({generation:'r13-'+seed,units,enabledSkills:enabled,costOverrides:costs,attackProfiles:{aidan:'attack',liam:equipped?'weakshot':'attack',dwarf:'attack',fiona:null,morwen:null,dancer:null},defenceProfiles:Object.fromEntries(units.filter(u=>u.side==='party').map(u=>[u.id,['aidan','dwarf'].includes(u.id)?'guard':'evade'])),advancedRules:true,seed});
  let challenges=0,success=0,skipped=0;
  const maxHp=units.filter(x=>x.side==='party').reduce((n,x)=>n+x.hp,0);
  for(let t=0;t<24&&b.status==='idle';t++){
   if(!b.begin().accepted)throw Error('begin');
   for(const id of b.unqueued){
    const a=b.read(id),es=b.units().filter(x=>x.side==='enemy'&&x.hp>0).sort((a,z)=>a.hp-z.hp),ps=b.units().filter(x=>x.side==='party'&&x.hp>0).sort((a,z)=>a.hp/a.maxHp-z.hp/z.maxHp);
    let skill='attack',target=es[0].id;
    if(policy!=='basic'){
     if(id==='aidan'&&a.tp>=30)skill='aidan.issen';
     if(id==='fiona'&&a.mp>=8){if(ps[0].hp/ps[0].maxHp<.6){skill='fiona.heal';target=ps[0].id}else skill='fiona.windbloom'}
     if(id==='dancer'&&a.mp>=8&&!a.effects.some(x=>x.type==='atk_up')){skill='dancer.inspire';target=undefined}
     if(id==='dwarf'){if(a.level>=10&&a.tp>=15&&es.some(x=>x.maxBreak>0&&!x.broken)){skill='dwarf.shieldbash';target=es.find(x=>x.maxBreak>0&&!x.broken).id}else if(a.mp>=3&&!a.effects.some(x=>x.type==='taunt')&&a.hp/a.maxHp>.5){skill='dwarf.taunt';target=id}}
     if(id==='morwen'){if(a.level>=10&&a.resonance>=3&&a.mp>=16)skill='morwen.abyss';else if(a.resonance>=1&&a.mp>=10&&a.level>=5)skill='morwen.runeflare';else if(a.mp>=8)skill='morwen.shadowbolt'}
    }
    if(!b.choose(id,skill,target).accepted)throw Error('choose '+id+' '+skill);
   }
   if(!b.seal().accepted)throw Error('seal');
   for(let j=0;j<=units.length&&b.status==='execute';j++){
    const a=b.advance(0);if(!a.accepted)break;
    if(a.inputMode){challenges++;if(policy==='perfect'){
     const e={token:a.actionId,actorId:a.inputActor,action:a.inputMode};
     if(a.inputMode==='amplify'){for(let k=0;k<=32;k++)b.input({...e,pointerId:1,primary:true,at:k*40,x:.5+.32*Math.cos(k*Math.PI/16),y:.5+.32*Math.sin(k*Math.PI/16)},k===0?'begin':k===32?'end':'sample')}
     else if(a.inputMode==='rhythm_buff'){for(const at of a.beats)b.rhythm({...e,at})}else b.input({...e,at:a.impactAt});
    }else skipped++}
    const f=b.finish({skip:true});if(!f.accepted)throw Error('finish '+f.reason);
    if(f.timing?.success||f.rhythm?.success)success++;
   }
   if(b.status==='execute')throw Error('round bound');
  }
  const p=b.units().filter(x=>x.side==='party');if(p.some(x=>x.hp<0||x.hp>x.maxHp||x.mp<0||x.mp>x.maxMp||x.tp<0||x.tp>100))throw Error('resource bounds');
  if(policy==='perfect'&&success!==challenges)throw Error('perfect mismatch '+success+'/'+challenges);
  return {team,level,equipped,scenario,policy,seed,progression,outcome:b.status==='idle'?'timeout':b.status,rounds:b.round,hpPct:Math.round(p.reduce((n,x)=>n+x.hp,0)/maxHp*1000)/10,mp:p.reduce((n,x)=>n+x.mp,0),ko:p.filter(x=>!x.hp).length,challenges,success,skipped};
 }
}
function summarize(rows,keys){const map=new Map();for(const x of rows){const k=keys.map(y=>x[y]).join('|');if(!map.has(k))map.set(k,[]);map.get(k).push(x)}return [...map.values()].map(a=>({...Object.fromEntries(keys.map(k=>[k,a[0][k]])),n:a.length,wins:a.filter(x=>x.outcome==='victory').length,losses:a.filter(x=>x.outcome==='defeat').length,timeouts:a.filter(x=>x.outcome==='timeout').length,hp:Math.round(a.reduce((n,x)=>n+x.hpPct,0)/a.length*10)/10,rounds:Math.round(a.reduce((n,x)=>n+x.rounds,0)/a.length*10)/10,ko:Math.round(a.reduce((n,x)=>n+x.ko,0)/a.length*100)/100}))}
const read=p=>fs.readFileSync(path.join(__dirname,'..',p),'utf8');const w={};new Function('window',read('js/data/equipment-data.js'))(w);const raw=read('index.html');const db=new Function(raw.slice(raw.indexOf('const CHARACTER_DB='),raw.indexOf('const SKILL_DB='))+';return CHARACTER_DB')();const result=run(require('../js/battle-lab-candidate.js'),db,w.EquipmentData.items);console.log(JSON.stringify(result));
