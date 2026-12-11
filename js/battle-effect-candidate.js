// GAMEPLAY-R08: isolated effect execution ledger; trial-only values, no live activation.
function createEffectEngine(S,R,T,I){
 'use strict';
 const itemDefs=Object.freeze({'item.potion':Object.freeze({id:'potion',key:'hp',amount:45}),'item.ether':Object.freeze({id:'ether',key:'mp',amount:12})});
 const defaults=Object.freeze({
  'enemy.frenzy':{attackScale:.6,hits:2},'enemy.burst':{status:'atk_down',magnitude:.2,turns:3},
  'aidan.windcut':{damage:42,status:'spd_down',magnitude:.2,turns:2},
  'aidan.parry':{status:'physical_guard',magnitude:.5,turns:1},
  'fiona.heal':{heal:42},'fiona.leafheal':{heal:24},
  'fiona.windblessing':{status:'spd_up',magnitude:.2,turns:3},
  'fiona.forestembrace':{status:'regen',magnitude:.1,turns:3},
  'fiona.winddance':{status:'eva_up',magnitude:.15,turns:3},
  'morwen.shadowbolt':{magScale:2,resonanceGain:1},
  'morwen.runeflare':{magScale:2.5,resonanceRequired:1,resonanceSpend:1},
  'morwen.abyss':{magScale:4,resonanceRequired:3,resonanceSpend:3},
  'dwarf.taunt':{status:'taunt',magnitude:1,turns:2},
  'dwarf.cover':{status:'cover',magnitude:1,turns:2},
  'dwarf.shieldbash':{damage:35,breakLoss:30},
  'dancer.inspire':{status:'atk_up',magnitude:.2,turns:3},
  'dancer.windstep':{status:'spd_up',magnitude:.2,turns:3},
  'dancer.moonstep':{status:'mag_down',magnitude:.2,turns:3},
  'aidan.issen':{damage:55},'aidan.double':{damage:30,hits:2},
  'fiona.windbloom':{magScale:2}
 });
 for(const v of Object.values(defaults))Object.freeze(v);
 const valid=(n,min,max)=>Number.isFinite(n)&&n>=min&&n<=max;
 const types=new Set(['atk_up','atk_down','def_up','spd_up','spd_down','mag_up','mag_down','eva_up','regen','taunt','cover','physical_guard']);
 const reject=reason=>Object.freeze({accepted:false,reason});
 function create({generation,units,enabledSkills=[],costOverrides={},attackProfiles={},rhythmProfile={},timedActions=false,defenceProfiles={},statDamage=false,advancedRules=false,seed=1,boltMana=false,itemStock=null}){
  if(typeof generation!=='string'||!generation||!Array.isArray(units)||units.filter(u=>u?.side==='party').length>4||units.filter(u=>u?.side==='enemy').length>8)throw RangeError('encounter');
  enabledSkills=[...enabledSkills];costOverrides=Object.fromEntries(Object.entries(costOverrides).map(([k,v])=>[k,{...v}]));attackProfiles={...attackProfiles};rhythmProfile={...rhythmProfile,...(Array.isArray(rhythmProfile.beats)?{beats:[...rhythmProfile.beats]}:{})};
  defenceProfiles={...defenceProfiles};for(const [id,v] of Object.entries(defenceProfiles))if(!units.some(u=>u.id===id&&u.side==='party')||!['guard','evade',null].includes(v))throw RangeError('defence profile');
  R.create({token:'validate',actorId:'dancer',opensAt:0,profile:rhythmProfile});
  // validate scheduler's structural contract before any actions
  S.createRound({generation,round:1,units,enabledSkills,costOverrides,attackProfiles});
  if(!Number.isSafeInteger(seed)||seed<0||seed>4294967295)throw RangeError('seed');
  let randomState=seed>>>0;const random=()=>{randomState=(Math.imul(randomState,1664525)+1013904223)>>>0;return randomState/4294967296};
  const itemsEnabled=itemStock!==null;
  const initialStock=Object.freeze(Object.fromEntries(['potion','ether'].map(id=>[id,itemStock?.[id]??0])));
  if(itemsEnabled&&Object.values(initialStock).some(n=>!Number.isSafeInteger(n)||n<0))throw RangeError('item stock');
  const stock={...initialStock},reserved={potion:0,ether:0};
  const states=new Map(),effects=new Map(),allowed=enabledSkills.filter(id=>Object.hasOwn(defaults,id)).concat(itemsEnabled?Object.keys(itemDefs):[]),events=[];
  for(const u of units){
   if(!['front','back'].includes(u.row??'front')||!valid(u.maxHp,1,100000)||!valid(u.hp,0,u.maxHp)||!valid(u.maxMp,0,100000)||!valid(u.mp,0,u.maxMp)||!valid(u.atk,0,100000)||!valid(u.def,0,100000)||!valid(u.mag,0,100000)||!valid(u.maxBreak??0,0,100000)||!valid(u.break??u.maxBreak??0,0,u.maxBreak??0)||!Number.isInteger(u.resonance??0)||!valid(u.resonance??0,0,3))throw RangeError('stats');
   if(!valid(u.cri??5,0,100)||!valid(u.drain??0,0,1)||u.flags?.enemySkills!==undefined&&(!Array.isArray(u.flags.enemySkills)||u.flags.enemySkills.some(id=>!['enemy.burst','enemy.frenzy'].includes(id))))throw RangeError('combat stats');
   states.set(u.id,{...u,flags:{...u.flags,enemySkills:Object.freeze([...(u.flags?.enemySkills??[])])},maxBreak:u.maxBreak??0,break:u.break??u.maxBreak??0,resonance:u.resonance??0,broken:advancedRules&&u.side==='enemy'&&(u.maxBreak??0)>0&&(u.break??u.maxBreak)===0});effects.set(u.id,new Map());
  }
  let round=0,queue=null,pending=null,phase='idle',closed=false;
  const get=id=>states.get(id),live=id=>get(id)?.hp>0,fx=id=>effects.get(id);
  const read=id=>{const u=get(id);return u?Object.freeze({...u,flags:Object.freeze({...u.flags}),effects:Object.freeze([...fx(id).values()].map(x=>Object.freeze({...x})))}):null};
  function multiplier(id,stat){return [...fx(id).values()].filter(e=>e.type===stat+'_up'||e.type===stat+'_down').reduce((m,e)=>m*(e.type.endsWith('_up')?1+e.magnitude:1-e.magnitude),1)}
  function begin(){
   if(closed||phase!=='idle')throw Error('phase');round++;reserved.potion=reserved.ether=0;
   queue=S.createRound({generation,round,units:[...states.values()].map(u=>({...u,spd:u.spd*multiplier(u.id,'spd')})),enabledSkills:allowed,costOverrides,attackProfiles});
   phase='collect';return round;
  }
  function submit(input){if(phase!=='collect')return reject('phase');const s=defaults[input?.skillId],u=get(input?.actorId),item=Object.hasOwn(itemDefs,input?.skillId)?itemDefs[input.skillId]:null;if(s?.resonanceRequired&&(!u||u.resonance<s.resonanceRequired))return reject('resonance');if(item&&(!itemsEnabled||u?.side!=='party'||stock[item.id]-reserved[item.id]<=0))return reject('stock');const r=queue.submit(input);if(r.accepted&&item)reserved[item.id]++;return r}
  function seal(){if(phase!=='collect')throw Error('phase');phase='execute';return queue.seal()}
  function next(token,now=0){
   if(closed||phase!=='execute'||pending||token!==generation)return reject('phase_or_token');
   if(!valid(now,0,Number.MAX_SAFE_INTEGER/2-60000))return reject('clock');
   const a=queue.next(token);if(!a.accepted)return a;
   const d=defaults[a.skillId]??{},u=get(a.actorId);
   if(advancedRules&&u.broken){u.broken=false;u.break=u.maxBreak;queue.update(u.id,{[a.cost.key]:u[a.cost.key]});events.push(Object.freeze({accepted:false,reason:'break_skip',actorId:u.id}));return Object.freeze({accepted:false,reason:'break_skip',actorId:u.id})}
   if(d.resonanceRequired&&u.resonance<d.resonanceRequired){queue.update(u.id,{[a.cost.key]:u[a.cost.key]});return reject('resonance')}
   let rhythm=null;if(a.timing==='rhythm_buff')rhythm=R.create({token:a.actionId,actorId:a.actorId,opensAt:now,profile:rhythmProfile});
   let input=null,inputActor=a.actorId,mode=timedActions?a.timing:null,impactAt=null,closesAt=null;
   if(timedActions&&(a.kind==='attack'||a.kind==='melee')&&u.side==='enemy'){
    inputActor=enemyTarget(u.id,a.targets[0],'melee',true);mode=defenceProfiles[inputActor]??null;
   }
   if(mode==='amplify')input=I.createMagic({token:a.actionId,actorId:inputActor,opensAt:now});
   else if(mode==='weakshot')input=I.createAim({token:a.actionId,actorId:inputActor,opensAt:now});
   else if(mode==='attack'||((mode==='guard'||mode==='evade')&&u.side==='enemy')){
    impactAt=now+1000;closesAt=impactAt+400;
    input=T.createWindow({token:a.actionId,actorId:inputActor,action:mode,opensAt:now,impactAt,closesAt});
   }
   if(input){impactAt=input.impactAt??impactAt;closesAt=input.closesAt??closesAt}
   pending={a,d,rhythm,input,mode,inputActor,closesAt};
   return Object.freeze({...a,beats:rhythm?.times??null,inputMode:input?mode:rhythm?'rhythm_buff':null,inputActor,impactAt,closesAt:rhythm?.closesAt??closesAt});
  }
  function rhythmInput(input){return pending?.rhythm?pending.rhythm.submit(input):reject('no_rhythm')}
  function actionInput(input,step='submit'){
   if(!pending?.input||!['submit','begin','sample','end'].includes(step)||typeof pending.input[step]!=='function')return reject('no_input');
   return pending.input[step](input);
  }
  function apply(id,type,magnitude,turns,source){
   if(!types.has(type)||!valid(magnitude,0,1)||!Number.isInteger(turns)||turns<1)throw Error('effect');
   fx(id).set(type,{type,magnitude,turns,source,born:round});
  }
  function restore(id,amount){const u=get(id);if(u.hp<=0)return 0;const n=Math.min(u.maxHp-u.hp,Math.max(0,Math.round(amount)));u.hp+=n;return n}
  function enemyTarget(source,target,kind,single){
   if(!single)return target;
   const a=get(source),b=get(target);if(a.side!=='enemy'||b.side!=='party')return target;
   const taunter=[...states.values()].find(u=>u.side===b.side&&u.hp>0&&fx(u.id).has('taunt'));
   const actual=taunter?.id??target;
   if(kind==='magic')return actual;
   const cover=fx(actual).get('cover');return cover&&live(cover.source)?cover.source:actual;
  }
  function strike(source,target,base,kind,single,timing=null,timingActor=null,critical=false){
   const a=get(source),actual=enemyTarget(source,target,kind,single),b=get(actual);
   if(!live(actual))return {target:actual,damage:0};
   const form=T.formationFactor({kind,sourceRow:a.row??'front',targetRow:b.row??'front',frontAlive:[...states.values()].some(u=>u.side===b.side&&u.hp>0&&(u.row??'front')==='front')});
   const guard=fx(actual).get('physical_guard'),factor=kind==='magic'?1:guard?1-guard.magnitude:1;
   if(advancedRules&&a.side==='enemy'&&kind!=='magic'&&!(timing?.success&&timingActor===actual&&['guard','evade'].includes(timing.action))){const chance=Math.min(.5,fx(actual).get('eva_up')?.magnitude??0);if(chance>0&&random()<chance)return {target:actual,damage:0,evaded:true}}
   if(guard&&kind!=='magic')fx(actual).delete('physical_guard');
   const stat=kind==='magic'?'mag':'atk',raw=base*multiplier(source,stat)/multiplier(actual,'def')*(statDamage?Math.min(4,Math.max(.25,10/Math.max(1,b.def))):1);
   const success=timing?.accepted===true&&timing.success===true;
   const defence=success&&timingActor===actual&&['guard','evade'].includes(timing.action);
   const offence=success&&timingActor===source&&['attack','amplify','weakshot'].includes(timing.action);
   const f=defence?timing.factor:factor*(offence?timing.factor:1);
   const n=Math.min(b.hp,raw===0||f===0?0:Math.max(1,Math.round(raw*form*f*(critical?1.5:1))));b.hp-=n;
   const drained=advancedRules&&a.drain>0&&n>0?restore(source,Math.round(n*a.drain)):0;
   return {target:actual,damage:n,...(critical?{critical:true}:{}),...(drained?{drained}: {})};
  }
  function finish(actionId,{skip=false,at}={}){
   if(closed||phase!=='execute'||!pending||pending.a.actionId!==actionId)return reject('pending');
   const {a,d,rhythm,input,inputActor,closesAt}=pending,u=get(a.actorId);
   if(input&&!input.result){if(skip)input.cancel();else if(Number.isFinite(at)&&at>=closesAt){if(input.expire)input.expire(at);else input.cancel()}if(!input.result)return reject('input_pending')}
   if(rhythm&&!rhythm.result){if(skip)rhythm.cancel();else if(Number.isFinite(at))rhythm.expire(at);if(!rhythm.result)return reject('rhythm_pending')}
   const targets=a.targets.filter(live),item=Object.hasOwn(itemDefs,a.skillId)?itemDefs[a.skillId]:null;
   if(!live(u.id)||!targets.length||item&&(!itemsEnabled||stock[item.id]<=0||reserved[item.id]<=0)||u[a.cost.key]<a.cost.amount||(d.resonanceRequired&&u.resonance<d.resonanceRequired)){
    queue.update(u.id,{[a.cost.key]:u[a.cost.key]});pending=null;return reject('invalidated');
   }
   // All input validation completed; mutate the encounter-owned ledger once.
   pending=null;u[a.cost.key]-=a.cost.amount;
   if(item){stock[item.id]--;reserved[item.id]--;}
   const out=[],skill=S.find(u.id,a.skillId),kind=a.kind==='magic'?'magic':a.timing==='weakshot'?'ranged':'melee';
   if(a.skillId==='guard')apply(u.id,'physical_guard',.5,1,u.id);
   if(d.resonanceSpend)u.resonance-=d.resonanceSpend;
   for(const id of targets){
    if(item){const v=get(id),gain=Math.min(v[item.key==='hp'?'maxHp':'maxMp']-v[item.key],item.amount);v[item.key]+=gain;out.push({target:id,item:item.id,[item.key==='hp'?'heal':'mpGain']:gain});}
    if(d.heal)out.push({target:id,heal:restore(id,d.heal)});
    if(d.damage||d.magScale||d.attackScale||a.skillId==='attack'){
     const base=d.magScale?u.mag*d.magScale:(d.damage!==undefined&&statDamage?T.statScale(d.damage,u.atk,u.id==='aidan'?18:u.id==='dwarf'?17:20):(d.damage??u.atk*(d.attackScale??1)));
     const critical=advancedRules&&a.critical&&(u.cri??5)>0&&random()<(u.cri??5)/100;
     for(let i=0;i<(d.hits??1)&&live(id);i++)out.push(strike(u.id,id,base,kind,skill.target==='enemy_single',input?.result,inputActor,critical));
     const loss=d.breakLoss??(advancedRules&&u.side==='party'&&a.skillId==='attack'?10:0);
     if(loss&&live(id)&&(!advancedRules||get(id).maxBreak>0&&out.some(x=>x.target===id&&x.damage>0))){const b=get(id),before=b.break;if(!advancedRules||!b.broken){b.break=Math.max(0,b.break-loss);const broken=before>0&&b.break===0;if(advancedRules&&broken&&b.side==='enemy')b.broken=true;out.push({target:id,breakLoss:before-b.break,broken})}}
    }
    if(d.status&&live(id)){
     const mag=rhythm?R.amplifyBuff(d.magnitude,rhythm.result,d.status==='eva_up'?.5:1):d.magnitude;
     apply(id,d.status,mag,d.turns,u.id);out.push({target:id,status:d.status,magnitude:mag,turns:d.turns});
    }
   }
   if(d.resonanceGain)u.resonance=Math.min(3,u.resonance+d.resonanceGain);
   if(advancedRules&&u.side==='party'){const gain=a.skillId==='attack'?15:a.skillId==='guard'?10:0;if(gain){const old=u.tp;u.tp=Math.min(100,u.tp+gain);out.push({target:u.id,tpGain:u.tp-old})}if(boltMana&&u.id==='fiona'&&a.skillId==='attack'&&out.some(x=>x.damage>0)){const old=u.mp;u.mp=Math.min(u.maxMp,u.mp+3);out.push({target:u.id,mpGain:u.mp-old})}}
   for(const v of states.values())queue.update(v.id,{hp:v.hp,mp:v.mp,tp:v.tp});
   const result=Object.freeze({accepted:true,actionId,events:Object.freeze(out.map(Object.freeze)),rhythm:rhythm?.result??null,timing:input?.result??null});events.push(result);return result;
  }
  function end(){
   if(closed||phase!=='execute'||pending||queue.remaining>0)return reject('phase');
   const healed=[];
   for(const [id,map] of effects)for(const [type,e] of map){
    if(!live(id)){map.delete(type);continue;}
    if(type==='regen')healed.push({id,heal:restore(id,get(id).maxHp*e.magnitude)});
    // cast round counts as first round, including regeneration.
    if(--e.turns<=0)map.delete(type);
   }
   queue.close();reserved.potion=reserved.ether=0;phase='idle';return Object.freeze({accepted:true,healed:Object.freeze(healed.map(Object.freeze))});
  }
  function close(){closed=true;reserved.potion=reserved.ether=0;pending?.rhythm?.cancel();pending?.input?.cancel();pending=null;queue?.close();for(const map of effects.values())map.clear();phase='closed'}
  return Object.freeze({begin,submit,seal,next,rhythmInput,actionInput,finish,end,close,read,multiplier,itemAvailable:id=>itemsEnabled&&Object.hasOwn(stock,id)?stock[id]-reserved[id]:0,itemReceipt:()=>Object.freeze({initial:initialStock,remaining:Object.freeze({...stock}),used:Object.freeze(Object.fromEntries(Object.keys(stock).map(id=>[id,initialStock[id]-stock[id]])))}),get phase(){return phase},get round(){return round},history:()=>Object.freeze([...events])});
 }
 return Object.freeze({defaults,create});
}
if(typeof module!=='undefined'&&module.exports)module.exports=createEffectEngine(require('./battle-skill-contract-candidate.js'),require('./battle-rhythm-candidate.js'),require('./battle-tactics-candidate.js'),require('./battle-action-input-candidate.js'));
else if(typeof window!=='undefined')window.BattleEffectCandidate=createEffectEngine(window.BattleSkillContract,window.BattleRhythmCandidate,window.BattleTacticsCandidate,window.BattleActionInputCandidate);
