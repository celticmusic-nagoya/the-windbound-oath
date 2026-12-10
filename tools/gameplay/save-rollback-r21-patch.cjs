'use strict';
function patchRollback(sources,guardSource,prior,mode){
 'use strict';
 const edit=(s,a,b)=>{if(s.split(a).length!==2)throw Error('anchor '+a);return s.replace(a,b)};
 const read="window.SaveCatalogGuardCandidate.assertReadable";
 let {index,save,slots,hidden,battle}=sources;
 if(mode==='single'){({index,save}=prior(index,save,guardSource))}
 else if(mode==='slots'){
  index=edit(index,"const SAVE_KEY='windbound_oath_v028';",guardSource+"\nconst SAVE_KEY='windbound_oath_v028';");
  save=edit(save,"   const checkpoint=TrainingCheckpoint.prepare(saved,raw),data=EquipmentManager.migrateStarterSword(checkpoint.data),progress=data.prologue;",`   ${read}(saved,window.EquipmentData.items);\n   const checkpoint=TrainingCheckpoint.prepare(saved,raw),data=EquipmentManager.migrateStarterSword(checkpoint.data),progress=data.prologue;`);
  slots=edit(slots,"const store=storage(),k=key(n);if(store.getItem(k)!==null&&!overwrite)throw Error('Overwrite confirmation required');",`const store=storage(),k=key(n),old=read(n),guard=root.SaveCatalogGuardCandidate,catalog=root.EquipmentData.items;
  if(!guard.inspectRaw(raw,catalog).ok||(old&&!guard.inspectRaw(old.payload,catalog).ok))throw Error('元のセーブを保護しています。未対応の装備または不正な記録です。');
  if(old&&!overwrite)throw Error('Overwrite confirmation required');`);
  hidden=edit(hidden,"try{storage().setItem(key(kind),JSON.stringify(record));return true}catch{return false}",`try{const store=storage(),k=key(kind),old=store.getItem(k),guard=root.SaveCatalogGuardCandidate,catalog=root.EquipmentData.items;
   if(!guard.inspectRaw(raw,catalog).ok)return false;
   if(old!==null){const existing=read(kind);if(!existing.ok||!guard.inspectRaw(existing.record.payload,catalog).ok)return false}
   store.setItem(k,JSON.stringify(record));return true}catch{return false}`);
  battle=edit(battle,"try{store().setItem(KEY,JSON.stringify(snapshot));return true}catch{return false}",`try{const storage=store(),old=storage.getItem(KEY),guard=root.SaveCatalogGuardCandidate,catalog=root.EquipmentData.items;
   if(!guard.inspectRaw(raw,catalog).ok)return false;
   if(old!==null){const existing=inspect();if(!existing.ok||!guard.inspectRaw(existing.snapshot.payload,catalog).ok)return false}
   storage.setItem(KEY,JSON.stringify(snapshot));return true}catch{return false}`);
 }else throw Error('mode');
 index=edit(index,"  const d=EquipmentManager.migrateStarterSword(checkpoint.data);",`  const d=EquipmentManager.migrateStarterSword(checkpoint.data);\n  ${read}(d,window.EquipmentData.items);`);
 save=edit(save,"   let fallback=null;",`   ${read}(data,window.EquipmentData.items);\n   let fallback=null;`);
 return {index,save,slots,hidden,battle};
}
module.exports=patchRollback;
