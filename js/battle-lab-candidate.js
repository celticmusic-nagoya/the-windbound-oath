// GAMEPLAY-R11: testable encounter controller, no live game/save access.
function createBattleLab(E,S){
 'use strict';
 function create({generation,units,enabledSkills=[],costOverrides={},attackProfiles={},defenceProfiles={},advancedRules=false,seed=1,boltMana=false,itemStock=null}){
  const b=E.create({generation,units,enabledSkills:advancedRules?[...enabledSkills,'enemy.frenzy','enemy.burst']:enabledSkills,costOverrides,attackProfiles,defenceProfiles,timedActions:true,statDamage:true,advancedRules,seed,boltMana,itemStock});
  enabledSkills=[...enabledSkills];costOverrides=Object.fromEntries(Object.entries(costOverrides).map(([id,c])=>[id,{...c}]));
  const ids=units.map(u=>u.id),party=units.filter(u=>u.side==='party').map(u=>u.id),enemy=units.filter(u=>u.side==='enemy').map(u=>u.id);
  const live=list=>list.filter(id=>b.read(id).hp>0);
  let status='idle',queued=new Set(),action=null,notices=[];
  const reject=reason=>Object.freeze({accepted:false,reason});
  const outcome=()=>!live(party).length?'defeat':!live(enemy).length?'victory':null;
  function terminal(){const o=outcome();if(o){status=o;b.close();action=null;return true}return false}
  function begin(){if(status!=='idle'||terminal())return reject('phase');b.begin();queued=new Set();status='collect';return {accepted:true}}
  function options(id){
   if(status!=='collect'||!live(party).includes(id)||queued.has(id))return [];
   const u=b.read(id);return [S.find(id,'attack'),S.find(id,'guard'),...(itemStock!==null?Object.values(S.itemSkills):[]),...S.list(id,u.level,u.flags).filter(s=>enabledSkills.includes(s.id)&&Object.hasOwn(E.defaults,s.id))].filter(Boolean);
  }
  function targets(id,skillId){
   const s=S.find(id,skillId);if(!s)return [];
   if(s.target==='self')return [id];if(s.target==='ally_other')return live(party).filter(x=>x!==id);
   if(s.target==='ally_single'||s.target==='ally_all')return live(party).filter(x=>s.id!=='item.ether'||x==='fiona');
   if(s.target==='enemy_single'||s.target==='enemy_all')return live(enemy);return [];
  }
  function commandInfo(id){
   const u=b.read(id);
   return Object.freeze(options(id).map(s=>{
    const cost=s.cost??costOverrides[s.id]??null,required=E.defaults[s.id]?.resonanceRequired??0;
    const reason=Object.hasOwn(S.itemSkills,s.id)&&b.itemAvailable(s.id.slice(5))<=0?'stock':!cost?'cost_unset':u[cost.key]<cost.amount?'resource':u.resonance<required?'resonance':!targets(id,s.id).length?'target':null;
    return Object.freeze({id:s.id,name:s.name??(s.id==='attack'?'攻撃':'防御'),cost:cost?Object.freeze({...cost}):null,required,available:!reason,reason});
   }));
  }
  function choose(actorId,skillId,target){if(status!=='collect'||!party.includes(actorId)||queued.has(actorId)||!options(actorId).some(s=>s.id===skillId))return reject('choice');const r=b.submit({token:generation,actorId,skillId,target});if(r.accepted)queued.add(actorId);return r}
  function seal(){if(status!=='collect'||live(party).some(id=>!queued.has(id)))return reject('missing_commands');for(const id of live(enemy)){const target=live(party).sort((a,c)=>b.read(a).hp/b.read(a).maxHp-b.read(c).hp/b.read(c).maxHp||(a<c?-1:1))[0];const u=b.read(id),pattern=u.flags?.enemySkills??[];let skillId='attack';if(advancedRules&&pattern.length&&b.round%3===2&&pattern.includes('enemy.burst'))skillId='enemy.burst';else if(advancedRules&&pattern.includes('enemy.frenzy')&&b.round%3===0)skillId='enemy.frenzy';const r=b.submit({token:generation,actorId:id,skillId,target});if(!r.accepted)throw Error('enemy command '+r.reason)}status='execute';return {accepted:true,order:b.seal()}}
  function advance(now){if(status!=='execute'||action)return reject('phase');if(terminal())return reject(status);for(let i=0;i<=ids.length;i++){const a=b.next(generation,now);if(a.accepted){action=a;return a}if(a.reason==='complete'){const r=b.end();if(!r.accepted)throw Error('end');status='idle';terminal();return reject(status==='idle'?'round_complete':status)}if(a.reason==='break_skip')notices.push(Object.freeze({type:'break_skip',actorId:a.actorId}));if(['phase_or_token','clock'].includes(a.reason))return a}throw Error('scheduler bound')}
  function finish(opts={}){if(!action)return reject('no_action');const r=b.finish(action.actionId,opts);if(r.accepted||r.reason==='invalidated'){action=null;terminal()}return r}
  function close(){b.close();action=null;status='closed'}
  return Object.freeze({begin,options,commandInfo,targets,choose,seal,advance,finish,close,input:(e,step)=>b.actionInput(e,step),rhythm:e=>b.rhythmInput(e),read:b.read,drainNotices:()=>{const out=Object.freeze([...notices]);notices=[];return out},units:()=>ids.map(b.read),itemReceipt:b.itemReceipt,get status(){return status},get action(){return action},get round(){return b.round},get unqueued(){return live(party).filter(id=>!queued.has(id))}});
 }
 return Object.freeze({create});
}
if(typeof module!=='undefined'&&module.exports)module.exports=createBattleLab(require('./battle-effect-candidate.js'),require('./battle-skill-contract-candidate.js'));
else if(typeof window!=='undefined')window.BattleLabCandidate=createBattleLab(window.BattleEffectCandidate,window.BattleSkillContract);
