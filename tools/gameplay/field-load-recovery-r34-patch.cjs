// R34 review-only replay after R31/R32. No live activation.
function index(source){
 function replace(a,b){if(source.split(a).length!==2)throw Error('R34 anchor: '+a);source=source.replace(a,b)}
 replace("      if(fieldCandidateSaveBlocked()){notice('戦闘処理の完了までコピーできません。');return}","      if(fieldCandidateSaveBlocked()||window.BattleLoading?.canSave===false||!LoadCoordinator.canSave||!MossForest.canSave){notice('復帰または戦闘処理の完了までコピーできません。');return}");
 replace("  return await LoadCoordinator.run(async token=>{\n  const previousFlags=","  const candidate=fieldCandidateHost?.blocksSave===true?fieldCandidateHost:null;\n  let restoredToken=null;\n  const ok=await LoadCoordinator.run(async token=>{\n  restoredToken=token;\n  const previousFlags=");
 replace("  await applyGrowthData(d,route,checkpoint,token);\n  renderSystemTab('status');","  await applyGrowthData(d,route,checkpoint,token);\n  LoadCoordinator.assertCurrent(token);\n  if(candidate&&candidate===fieldCandidateHost&&!document.body.classList.contains('battleMode')){\n   // Old normal command/result state is no longer the owner after a successful restore.\n   clearBattleResultOwner();normalActs=[];attackBattleBusy=false;\n  }\n  renderSystemTab('status');");
 replace("  },()=>loadGrowthData(slot));\n }catch(e){","  },()=>loadGrowthData(slot));\n  if(!ok)return false;\n  if(candidate){\n   if(candidate!==fieldCandidateHost||restoredToken===null||!LoadCoordinator.current(restoredToken)||LoadCoordinator.phase!=='READY')return false;\n   if(candidate.blocksSave===true&&candidate.release()?.accepted!==true){notice('復帰後の戦闘状態を確認できません。保存は保護されています。');return false;}\n  }\n  return true;\n }catch(e){");
 return source;
}
function slots(source){
 function replace(a,b){if(source.split(a).length!==2)throw Error('R34 slots anchor: '+a);source=source.replace(a,b)}
 replace(" function save(n,raw,{overwrite=false,now=new Date().toISOString()}={}){\n  validSlot(n);"," function guardWrite(){if(typeof root?.fieldCandidateSaveBlocked==='function'&&root.fieldCandidateSaveBlocked()===true)throw Error('Battle transaction active');}\n function save(n,raw,{overwrite=false,now=new Date().toISOString()}={}){\n  guardWrite();validSlot(n);");
 replace("function remove(n,{confirmed=false}={}){validSlot(n);","function remove(n,{confirmed=false}={}){guardWrite();validSlot(n);");
 return source;
}
module.exports={index,slots};
