'use strict';
function patchReaders(index,save,guardSource){
 'use strict';
 const edit=(s,a,b)=>{if(s.split(a).length!==2)throw Error('anchor '+a);return s.replace(a,b)};
 // The guard is defined before the ordinary save code, data read lazily.
 const anchor="const SAVE_KEY='windbound_oath_v028';";
 index=edit(index,anchor,guardSource+"\n"+anchor);
 index=edit(index," const data={version:30,inventory:Inventory.serialize()", " if(!window.SaveCatalogGuardCandidate.inspectRaw(localStorage.getItem(SAVE_KEY),window.EquipmentData.items).ok){notice('元のセーブを保護しています。未対応の装備または不正な記録です。');return}\n const data={version:30,inventory:Inventory.serialize()");
 index=edit(index," localStorage.setItem(SAVE_KEY,JSON.stringify(data));"," if(!window.SaveCatalogGuardCandidate.inspect(data,window.EquipmentData.items).ok){notice('未対応の装備を含む記録は保存できません。');return}\n localStorage.setItem(SAVE_KEY,JSON.stringify(data));");
 index=edit(index,"  const checkpoint=TrainingCheckpoint.prepare(saved,raw);","  window.SaveCatalogGuardCandidate.assertReadable(saved,window.EquipmentData.items);\n  const checkpoint=TrainingCheckpoint.prepare(saved,raw);");
 save=edit(save,"   const checkpoint=TrainingCheckpoint.prepare(saved,raw),data=EquipmentManager.migrateStarterSword(checkpoint.data),progress=data.prologue;","   window.SaveCatalogGuardCandidate.assertReadable(saved,window.EquipmentData.items);\n   const checkpoint=TrainingCheckpoint.prepare(saved,raw),data=EquipmentManager.migrateStarterSword(checkpoint.data),progress=data.prologue;");
 return {index,save};
}
module.exports=patchReaders;
