// GAMEPLAY-R07: skill contract / round scheduler, isolated; no live activation.
function createSkillContract(){
 'use strict';
 const entry=(id,lv,name,kind,target,cost,extra={})=>Object.freeze({id,lv,name,kind,target,cost:cost?Object.freeze(cost):null,...extra});
 const mp=n=>({key:'mp',amount:n}),tp=n=>({key:'tp',amount:n});
 const catalog=Object.freeze({
 aidan:Object.freeze([
 entry('aidan.issen',1,'一閃','melee','enemy_single',tp(30),{legacy:'skill',timing:'attack',power:55}),
 entry('aidan.windcut',5,'風切り','melee','enemy_single',tp(25),{timing:'attack',effect:'spd_down'}),
 entry('aidan.parry',9,'受け流し','defence','self',tp(20),{timing:'guard',effect:'physical_guard'}),
 entry('aidan.double',14,'二連閃','melee','enemy_single',tp(45),{timing:'attack',hits:2})]),
 fiona:Object.freeze([
 entry('fiona.heal',1,'ヒール','heal','ally_single',mp(8),{legacy:'heal'}),
 entry('fiona.prayer',1,'風の祈り','resource','self',mp(6),{legacy:'prayer',rune:28}),
 entry('fiona.windbloom',1,'風花の舞','magic','enemy_single',mp(8),{legacy:'windbloom',timing:'amplify',element:'wind',magScale:2}),
 entry('fiona.leafheal',5,'若葉の癒し','heal','ally_all',mp(14)),
 entry('fiona.windblessing',9,'風の加護','buff','ally_all',mp(10),{effect:'spd_up'}),
 entry('fiona.forestembrace',14,'森の抱擁','buff','ally_all',mp(18),{effect:'regen'}),
 entry('fiona.winddance',1,'風の舞','buff','ally_all',mp(10),{legacy:'winddance',learnFlag:'windDance',effect:'eva_up'})]),
 liam:Object.freeze([
 entry('liam.quickslash',1,'クイックスラッシュ','melee','enemy_single',null,{timing:'attack'}),
 entry('liam.steal',5,'スティール','utility','enemy_single',null),
 entry('liam.treasure',10,'トレジャーセンス','field','none',null)]),
 morwen:Object.freeze([
 entry('morwen.shadowbolt',1,'シャドウボルト','magic','enemy_single',null,{timing:'amplify',element:'shadow',resonanceGain:1}),
 entry('morwen.runeflare',5,'ルーンフレア','magic','enemy_single',null,{timing:'amplify'}),
 entry('morwen.abyss',10,'深淵共鳴','magic','enemy_single',null,{timing:'amplify',element:'shadow',resonanceRequired:3})]),
 dwarf:Object.freeze([
 entry('dwarf.taunt',1,'挑発','buff','self',null,{effect:'taunt'}),
 entry('dwarf.cover',5,'かばう','defence','ally_other',null,{timing:'guard',effect:'cover'}),
 entry('dwarf.shieldbash',10,'シールドバッシュ','melee','enemy_single',null,{timing:'attack',effect:'break'})]),
 dancer:Object.freeze([
 entry('dancer.inspire',1,'鼓舞の舞','buff','ally_all',null,{timing:'rhythm_buff',effect:'atk_up'}),
 entry('dancer.windstep',5,'風舞','buff','ally_all',null,{timing:'rhythm_buff',effect:'spd_up'}),
 entry('dancer.moonstep',10,'月舞','debuff','enemy_all',null,{effect:'mag_down'})])
 });
 const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
 const finite=(n,min=0,max=100000)=>Number.isFinite(n)&&n>=min&&n<=max;
 const basic=Object.freeze({attack:Object.freeze({id:'attack',lv:1,kind:'attack',target:'enemy_single',cost:Object.freeze({key:'tp',amount:0})}),guard:Object.freeze({id:'guard',lv:1,kind:'defence',target:'self',cost:Object.freeze({key:'tp',amount:0})})});
 const itemSkills=Object.freeze({'item.potion':entry('item.potion',1,'きずぐすり','item','ally_single',tp(0)),'item.ether':entry('item.ether',1,'魔力の雫','item','ally_single',tp(0))});
 const enemySkills=Object.freeze({
  'enemy.frenzy':entry('enemy.frenzy',1,'狂爪連撃','melee','enemy_single',tp(0),{hits:2}),
  'enemy.burst':entry('enemy.burst',1,'腐蝕の波動','debuff','enemy_single',tp(0),{effect:'atk_down'})
 });
 function list(actor,level,flags={}){
  if(!own(catalog,actor)||!Number.isInteger(level)||level<1||level>50)return Object.freeze([]);
  return Object.freeze(catalog[actor].filter(s=>s.lv<=level&&(!s.learnFlag||flags[s.learnFlag]===true)));
 }
 function find(actor,id){return own(basic,id)?basic[id]:own(itemSkills,id)&&own(catalog,actor)?itemSkills[id]:own(catalog,actor)?catalog[actor].find(s=>s.id===id):own(enemySkills,id)?enemySkills[id]:undefined}
 // Only proposals with known execution contracts or explicitly enabled by a reviewed adapter can be dispatched.
 function createRound({generation,round,units,enabledSkills=[],costOverrides={},attackProfiles={},legacyCritical=true}){
  if(typeof generation!=='string'||!generation||!Number.isInteger(round)||round<1||!Array.isArray(units)||units.length<2||units.length>12||!Array.isArray(enabledSkills))throw RangeError('round');
  const enabled=new Set(enabledSkills),states=new Map(),queue=new Map();
  const overrides=new Map();for(const [id,c] of Object.entries(costOverrides)){const s=Object.values(catalog).flat().find(x=>x.id===id);if(!s||s.cost||!['mp','tp'].includes(c?.key)||!Number.isInteger(c.amount)||c.amount<0||c.amount>100)throw RangeError('cost override');overrides.set(id,Object.freeze({...c}))}
  const profiles=new Map();for(const [id,v] of Object.entries(attackProfiles)){if(!own(catalog,id)||!['attack','weakshot',null].includes(v))throw RangeError('attack profile');profiles.set(id,v)}
  const costFor=s=>s.cost??overrides.get(s.id);let sealed=false,closed=false,order=[],cursor=0;
  for(const u of units){
   if(typeof u?.id!=='string'||!u.id||states.has(u.id)||!['party','enemy'].includes(u.side)||(u.side==='party'&&(!own(catalog,u.id)||u.joined!==true)||u.side==='enemy'&&own(catalog,u.id))||!finite(u.hp)||!finite(u.spd)||!finite(u.mp)||!finite(u.tp,0,100)||!Number.isInteger(u.level)||u.level<1||u.level>50)throw RangeError('unit');
   states.set(u.id,{...u,flags:{...u.flags}});
  }
  if(![...states.values()].some(u=>u.side==='party')||![...states.values()].some(u=>u.side==='enemy'))throw RangeError('sides');
  const reject=reason=>Object.freeze({accepted:false,reason});
  function candidates(actor,skill){
   const live=[...states.values()].filter(u=>u.hp>0),same=live.filter(u=>u.side===actor.side),other=live.filter(u=>u.side!==actor.side);
   switch(skill.target){case 'self':return [actor.id];case 'ally_other':return same.filter(u=>u.id!==actor.id).map(u=>u.id);case 'ally_single':case 'ally_all':return same.filter(u=>skill.id!=='item.ether'||u.id==='fiona').map(u=>u.id);case 'enemy_single':case 'enemy_all':return other.map(u=>u.id);default:return []}
  }
  function gate(actor,skill){
   if(!actor||actor.hp<=0||!skill)return 'actor_or_skill';
   if(actor.side==='enemy'&&!own(basic,skill.id)&&(!own(enemySkills,skill.id)||!enabled.has(skill.id)||!actor.flags.enemySkills?.includes(skill.id)))return 'enemy_skill';
   if(skill.lv>actor.level||skill.learnFlag&&actor.flags[skill.learnFlag]!==true)return 'not_learned';
   if(skill.kind==='field')return 'field_only';
   if(!own(basic,skill.id)&&(!enabled.has(skill.id)||!costFor(skill)))return 'not_wired';
   const cost=costFor(skill);if(cost.amount>actor[cost.key])return 'resource';
   return null;
  }
  function submit({token,actorId,skillId,target}={}){
   if(closed||sealed||token!==generation)return reject('phase_or_token');
   if(queue.has(actorId))return reject('duplicate');
   const actor=states.get(actorId),skill=find(actorId,skillId),err=gate(actor,skill);if(err)return reject(err);
   const ids=candidates(actor,skill);if(!ids.length||skill.target.endsWith('_all')&&target!==undefined||!skill.target.endsWith('_all')&&!ids.includes(target))return reject('target');
   queue.set(actorId,Object.freeze({actorId,skillId,target}));return Object.freeze({accepted:true});
  }
  function seal(){
   if(closed||sealed)throw Error('phase');sealed=true;
   order=[...queue.keys()].sort((a,b)=>states.get(b).spd-states.get(a).spd|| (a<b?-1:a>b?1:0));
   return Object.freeze([...order]);
  }
  function update(id,patch){
   if(closed||!states.has(id)||!patch||Object.keys(patch).some(k=>!['hp','mp','tp'].includes(k)||!finite(patch[k],0,k==='tp'?100:100000)))throw RangeError('update');
   Object.assign(states.get(id),patch);
  }
  function next(token){
   if(closed||!sealed||token!==generation)return reject('phase_or_token');
   if(cursor>=order.length)return reject('complete');
   const id=order[cursor++],a=queue.get(id),actor=states.get(id),skill=find(id,a.skillId);
   const err=gate(actor,skill);if(err)return reject(err);
   const ids=candidates(actor,skill),targets=skill.target.endsWith('_all')?ids:ids.includes(a.target)?[a.target]:[];
   if(!targets.length)return reject('target');
   const cost=costFor(skill);actor[cost.key]-=cost.amount;
   const timing=skill.timing??(skill.id==='attack'&&actor.side==='party'?(profiles.has(id)?profiles.get(id):(['aidan','liam','dwarf'].includes(id)?'attack':null)):null);
   return Object.freeze({accepted:true,actionId:generation+':'+round+':'+id,actorId:id,skillId:skill.id,kind:skill.kind,targets:Object.freeze(targets),cost,timing,critical:legacyCritical&&skill.id==='attack'&&actor.side==='party',effect:skill.effect??null});
  }
  function close(){closed=true;}
  return Object.freeze({submit,seal,next,update,close,read:id=>states.has(id)?Object.freeze({...states.get(id),flags:Object.freeze({...states.get(id).flags})}):null,get remaining(){return order.length-cursor}});
 }
 return Object.freeze({catalog,itemSkills,list,find,createRound});
}
const BattleSkillContract=createSkillContract();
if(typeof module!=='undefined'&&module.exports)module.exports=BattleSkillContract;
else if(typeof window!=='undefined')window.BattleSkillContract=BattleSkillContract;
