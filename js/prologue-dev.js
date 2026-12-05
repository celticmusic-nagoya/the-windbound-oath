// DEV scene preparation is isolated from normal progression and persistent saves.
(() => {
 // The early runtime environment owns this immutable flag.
 const DEV_MODE=window.WINDBOUND_DEV===true;
 document.body.classList.toggle('developmentMode',DEV_MODE);
 if(!DEV_MODE){devJump=()=>false;document.querySelectorAll('.dev-only-command,#devBtn,#devPanel button,#devPanel select').forEach(b=>b.disabled=true);return;}
 const indicator=document.createElement('span');indicator.id='devBuildIndicator';indicator.textContent='DEV BUILD · '+(document.querySelector('meta[name="build-version"]')?.content||'2.5.1a');document.body.append(indicator);
 const entries=[['opening','01 エイダンの家'],['training','02 訓練 / フィオナ'],['sunset','03 夕暮れ'],['attack','04 リルド村襲撃'],['mother','05 母娘救出'],['fionaRescue','06 フィオナ救出'],['north','07 北の道'],['escape','08 川への脱出'],['forest','09 苔の森入口'],['moss1','10 森の穢れ 1'],['moss2','11 森の穢れ 2'],['moss3','12 森の穢れ 3'],['barrierBefore','13 結界解除前'],['barrierAfter','14 結界解除後'],['lou','15 ルーとの出会い'],['altar','16 古代祭壇 / 誓いの剣'],['raider','17 ゴブリンレイダー'],['aftermath','18 戦いの後'],['fort','19 ドゥンヴァル砦'],['prologueEnd','20 プロローグ終了'],['rilde_ruin','21 リルド村・襲撃後'],['fort_free','22 砦・自由行動'],['map:fort_dunvall_01_courtyard','M1 砦・中庭'],['map:fort_dunvall_02_ramparts','M2 砦・城壁'],['map:fort_dunvall_03_keep','M3 砦・主塔'],['map:royal_capital_00_gate','M4a 王都・南大城門と旅人街'],['map:royal_in_guild','M4b 王都・ギルド兼大酒場'],['map:royal_in_inn','M4c 王都・宿屋'],['map:royal_capital_01_market','M4 王都・商業区'],['map:royal_capital_02_castle_plaza','M5 王都・城前広場'],['map:royal_capital_03_residential','M6 王都・住宅街'],['map:road_dunvall_capital_01','M7 街道（王都一望の丘）'],['map:fort_in_tavern','M8 砦・酒場（リアム）'],['map:dev_monster_arena','DEV　モンスター配置アリーナ'],['map:dev_height_proto','DEV　高さプロトタイプ(2.5D)']];
 const old=devJump;let sandbox=false;
 const save=saveGrowthData,load=loadGrowthData;
 saveGrowthData=function(){if(sandbox){notice('DEVジャンプ中は通常セーブを保護しています。ロードか再読み込みで解除できます。');return}return save()};
 loadGrowthData=async function(){const value=await load();if(value===true&&sandbox){try{if(JSON.parse(localStorage.getItem(SAVE_KEY))?.prologue?.version===1)sandbox=false}catch{}}return value};
 devJump=function(key){
  if(key==='reunion')key='north';
  if(!entries.some(([k])=>k===key))return false;
  sandbox=true;PrologueCombat.cancel();BattleTargetSelector.cancel();
  window.BattleCritical?.resetForce();const criticalButton=document.querySelector('#devForceCritical');if(criticalButton)criticalButton.textContent='DEV｜次の通常攻撃を会心に';
  document.querySelector('#battleResult').style.display='none';resultCallback=null;
  devResetScreens();
  document.body.classList.remove('battleMode','normalBattleMode','raiderBattleMode','raiderFinishing','soloRescue','battleResultMode','villageAttack','northAssault','actionCinematic');
  document.querySelectorAll('.actionFocus,.actionTarget,.actionDim,.actionPose,.raiderKO,.taintedKO').forEach(el=>el.classList.remove('actionFocus','actionTarget','actionDim','actionPose','raiderKO','taintedKO'));
  for(const el of document.querySelectorAll('#attackBattle *,#raiderBattle *'))for(const animation of el.getAnimations())animation.cancel();
  attackBattleBusy=false;rbBusy=false;forestActive=false;room='';target=itarget=null;
  document.querySelector('#northEscape').style.display='none';document.querySelector('#escapeGob').style.display='none';document.querySelector('#escapeScene').style.filter='';document.querySelector('#forestScene').classList.remove('windRestored');
  for(const id of ['ag1','ag2','ag3','ag4'])document.querySelector('#'+id).style.opacity='';document.querySelector('#oathSword').style.filter='';
  setNormalCommandDrawer(false);setRaiderCommandDrawer(false);document.querySelector('#normalItems').classList.remove('isOpen');
  const index=entries.findIndex(([k])=>k===key),pastVillage=index>=6,pastForest=index>=14;
  const n=key==='moss2'?1:key==='moss3'?2:(key==='barrierAfter'||pastForest)?3:0;
  PrologueProgress.seed(n,pastVillage?['attackGob1','attackGob2',...(index>=8?['northGob1','northGob2']:[])]:key==='fionaRescue'?['attackGob1']:[]);
  PartyManager.support.joined=index>=18;
  attackStep=pastVillage?2:key==='fionaRescue'?1:0;northPhase=index>=8?3:key==='north'?1:0;forestStoneSeen=index>=9;louFound=index>=15;
  if(window.MossForest)MossForest.reset();
  PrologueProgress.sync();
  if(key==='mother'||key==='fionaRescue'){
   old('attack');closeDialogue();startAttackBattle(key==='mother'?'attackGob1':'attackGob2',100);
  }else if(key.startsWith('moss')||key.startsWith('barrier')){
   closeDialogue();forestStoneSeen=true;storyStage=key.startsWith('moss')?9:10;PrologueProgress.sync();
   if(key.startsWith('moss')){const i=Number(key.at(-1)),pos=[[4740,5725],[5672,4750],[4215,4175]][i-1];
    forestDevEnterA3(pos[0]-120,pos[1]).then(()=>startAttackBattle('forestGob'+i,100)).catch(()=>{});}
   else forestDevEnterA3(3910,3340).then(()=>{PrologueProgress.sync();setObj(PrologueProgress.objective());}).catch(()=>{});
  }else if(key==='lou'){
   old('lou');PrologueProgress.sync();
   Promise.resolve(window.__devEnter).then(()=>startLouIntro()).catch(()=>{});
  }else old(key);
  if(key==='forest')PrologueProgress.sync();
  // Later destinations need the released forest and Lou, not only a scene index.
  if(index>=15){louFound=true;forestStoneSeen=true;PrologueProgress.sync()}
  renderJournal();return true;
 };
 const tools=document.createElement('div');tools.id='devBattleTools';const kill=document.createElement('button');kill.id='devInstantKill';kill.textContent='DEV｜生存敵を全てKO';kill.onclick=()=>PrologueCombat.instantKill(document.body.classList.contains('raiderBattleMode')?'raider':'normal');const crit=document.createElement('button');crit.id='devForceCritical';crit.textContent='DEV｜次の通常攻撃を会心に';crit.onclick=()=>{BattleCritical.force();crit.textContent='DEV｜次の通常攻撃：会心予約中'};tools.append(kill,crit);document.querySelector('#devPanel').append(tools);
 const grid=document.querySelector('#devGrid');grid.replaceChildren();for(const [key,name]of entries){const b=document.createElement('button');b.dataset.jump=key;b.textContent=name;grid.append(b)}
})();
