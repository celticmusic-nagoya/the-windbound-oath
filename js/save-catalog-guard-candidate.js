// R20 review-only read/overwrite gate; no storage access.
function makeGuard(){
 'use strict';
 const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
 const object=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
 function inspect(saved,catalog){
  if(!object(saved)||!object(catalog))return Object.freeze({ok:false,reason:'invalid',unknown:Object.freeze([])});
  const found=new Set();
  const bag=saved.inventory?.gear;
  if(bag!==undefined&&(!object(bag)||Object.values(bag).some(n=>!Number.isSafeInteger(n)||n<0)))return Object.freeze({ok:false,reason:'invalid_gear',unknown:Object.freeze([])});
  for(const [id,n] of Object.entries(bag??{}))if(n>0&&!own(catalog,id))found.add(id);
  const worn=saved.equipment?.state;
  if(worn!==undefined&&!object(worn))return Object.freeze({ok:false,reason:'invalid_equipment',unknown:Object.freeze([])});
  for(const w of Object.values(worn??{})){if(!object(w)||Object.values(w).some(id=>typeof id!=='string'))return Object.freeze({ok:false,reason:'invalid_equipment',unknown:Object.freeze([])});for(const id of Object.values(w))if(!own(catalog,id))found.add(id)}
  return Object.freeze({ok:found.size===0,reason:found.size?'unknown_equipment':null,unknown:Object.freeze([...found].sort())});
 }
 function inspectRaw(raw,catalog){if(raw===null)return Object.freeze({ok:true,reason:null,unknown:Object.freeze([])});try{return inspect(JSON.parse(raw),catalog)}catch{return Object.freeze({ok:false,reason:'invalid',unknown:Object.freeze([])})}}
 function assertReadable(saved,catalog){const r=inspect(saved,catalog);if(!r.ok)throw Error('元のセーブを保護しています。未対応の装備または不正な記録です。');return true}
 return Object.freeze({inspect,inspectRaw,assertReadable});
}
if(typeof module!=='undefined'&&module.exports)module.exports=makeGuard();else if(typeof window!=='undefined')window.SaveCatalogGuardCandidate=makeGuard();
