// Offline simulator with synthetic identifiers and an injected fake API.
// The deployment adapter and CLI are maintained separately.
export const BASE="00000000-0000-4000-8000-000000000001";
export const HEAD="0000000000000000000000000000000000000000";
export const WORKER_SHA="0000000000000000000000000000000000000000000000000000000000000000";
const bindings=[["FIXTURE_AUDIENCE","plain_text"],["FIXTURE_IDENTITY","secret_text"],["FIXTURE_ISSUER","plain_text"],["FIXTURE_STATUS","plain_text"]];
const tag="fixture-candidate";
const uid=x=>typeof x==="string"&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(x);
const check=(v,msg)=>{if(!v)throw Error(msg);};
const full=(d,id)=>d?.versions?.length===1&&d.versions[0].version_id===id&&d.versions[0].percentage===100;
function sameBindings(version,expected){
 const b=version?.resources?.bindings;
 return Array.isArray(b)&&JSON.stringify(b.map(x=>[x.name,x.type]).sort())===JSON.stringify([...expected].sort());
}
async function state(api){
 const d=await api.get("/deployments");
 check(Array.isArray(d.deployments)&&d.deployments.length,"deployment unavailable");
 return d.deployments[0];
}
async function baseline(api){
 const v=await api.get("/versions/"+BASE);
 check(v.id===BASE&&v.number===10&&sameBindings(v,bindings),"baseline version/bindings mismatch");
 check(v.resources?.script_runtime?.compatibility_date==="2025-01-01","runtime mismatch");
 const sub=await api.get("/subdomain");
 check(sub.enabled===true&&sub.previews_enabled===false,"preview exposure or subdomain mismatch");
 return v;
}
async function currentBase(api){
 await baseline(api);
 const current=await state(api);
 check(full(current,BASE),"fixture baseline not sole active version");
 return current;
}
async function candidate(api,id){
 check(uid(id)&&id!==BASE,"invalid candidate ID");
 const v=await api.get("/versions/"+id);
 check(v.id===id&&v.annotations?.["workers/tag"]===tag&&v.annotations?.["workers/commit_sha"]===HEAD,"candidate provenance mismatch");
 check(sameBindings(v,[...bindings,["FIXTURE_SECRET","secret_text"]]),"candidate bindings mismatch");
 check(v.resources?.script_runtime?.compatibility_date==="2025-01-01","candidate runtime mismatch");
 check(typeof v.resources?.script?.etag==="string"&&v.resources.script.etag.length>0,"missing provider etag");
 return v;
}
export async function register(api,workerBytes,digest,privateToken){
 check(digest===WORKER_SHA,"worker SHA mismatch");
 check(typeof privateToken==="string"&&privateToken.length>0,"private read secret missing");
 const before=await currentBase(api);
 const list=await api.get("/versions");
 check(Array.isArray(list.items)&&list.items[0]?.id===BASE,"latest upload is not fixture baseline; inherit/retry HOLD");
 const metadata={main_module:"worker.js",compatibility_date:"2025-01-01",compatibility_flags:[],
   annotations:{"workers/tag":tag,"workers/commit_sha":HEAD,"workers/message":"fixture registration"},
   bindings:[...bindings.map(([name])=>({name,type:"inherit"})),{name:"FIXTURE_SECRET",type:"secret_text",text:privateToken}]};
 // Only /versions; no deployment; strict inherit; no migrations.
 const created=await api.upload("/versions?bindings_inherit=strict",metadata,workerBytes);
 check(uid(created.id)&&created.id!==BASE,"unknown upload result; reconcile, do not retry");
 const v=await candidate(api,created.id);
 const after=await state(api);
 check(after.id===before.id&&full(after,BASE),"unexpected deployment change; HOLD");
 return {candidate:created.id,etag:v.resources.script.etag,sourceSha256:digest,baseline:BASE,traffic:"fixture baseline unchanged"};
}
async function setTraffic(api,id){
 return api.deploy("/deployments",{strategy:"percentage",versions:[{version_id:id,percentage:100}],annotations:{"workers/message":"fixture recovery"}});
}
export async function recover(api,id,approvedEtag){
 await baseline(api);
 const v=await candidate(api,id);
 check(v.resources.script.etag===approvedEtag,"candidate etag mismatch");
 const current=await state(api);
 if(full(current,BASE))return {restored:true,alreadyBase:true};
 check(full(current,id),"unexpected active deployment; no overwrite");
 let uncertain=false;
 try{await setTraffic(api,BASE);}catch{uncertain=true;}
 const after=await state(api);
 check(full(after,BASE),"RESTORE_UNCONFIRMED: operator emergency rollback required");
 return {restored:true,uncertain};
}
export async function trial(api,id,approvedEtag,probe){
 await currentBase(api);
 const v=await candidate(api,id);
 check(v.resources.script.etag===approvedEtag,"candidate etag mismatch");
 let result,failed=false,restored;
 // Caller must hold external single-writer fence. A killed runner cannot guarantee finally.
 try{
   await setTraffic(api,id);
   check(full(await state(api),id),"candidate traffic unconfirmed");
   result=await probe();
 }catch{failed=true;}
 finally{restored=await recover(api,id,approvedEtag);}
 check(restored.restored,"restore failed");
 check(!failed,"trial failed; fixture baseline restored");
 return {result,restored:true};
}
