import assert from "node:assert/strict";

// Pure transport state-machine tests. Fake API only; never network.
import {BASE,HEAD,WORKER_SHA,register,trial,recover} from "./transport.mjs";
export async function runTests(){
 const cid="11111111-1111-4111-8111-111111111111",other="22222222-2222-4222-8222-222222222222",etag="fixture-etag";
 const orig=[{name:"FIXTURE_AUDIENCE",type:"plain_text"},{name:"FIXTURE_IDENTITY",type:"secret_text"},{name:"FIXTURE_ISSUER",type:"plain_text"},{name:"FIXTURE_STATUS",type:"plain_text"}];
 function fake(){
  let active=BASE,latest=BASE,n=0,uploads=0,deploys=[],wrong=false,preview=false,failDeploy=false,unknownUpload=false;
  const ver=(id)=>({id,number:id===BASE?10:11,annotations:{"workers/tag":"fixture-candidate","workers/commit_sha":HEAD},resources:{bindings:id===BASE?orig:[...orig,{name:"FIXTURE_SECRET",type:"secret_text"}],script_runtime:{compatibility_date:"2025-01-01"},script:{etag:wrong?"wrong":etag}}});
  const api={async get(p){if(p==="/deployments")return {deployments:[{id:"d"+n,versions:[{version_id:active,percentage:100}]}]};if(p==="/subdomain")return {enabled:true,previews_enabled:preview};if(p==="/versions")return {items:[{id:latest}]};if(p.startsWith("/versions/"))return ver(p.slice(10));throw Error("unexpected path");},
    async upload(p,m,b){if(p!=="/versions?bindings_inherit=strict"||m.migrations||m.bindings.length!==5||m.bindings[4].name!=="FIXTURE_SECRET"||b!=="fixture")throw Error("wrong request");uploads++;latest=cid;if(unknownUpload)throw Error("timeout");return {id:cid};},
    async deploy(p,b){if(p!=="/deployments"||b.strategy!=="percentage"||b.versions.length!==1||b.versions[0].percentage!==100)throw Error("wrong deploy");active=b.versions[0].version_id;deploys.push(active);n++;if(failDeploy&&active===cid)throw Error("timeout after accepted");return {};}};
  return {api,stats:()=>({active,latest,uploads,deploys}),setActive:x=>{active=x;},setLatest:x=>{latest=x;},setWrong:()=>{wrong=true;},setPreview:()=>{preview=true;},setFail:()=>{failDeploy=true;},setUnknownUpload:()=>{unknownUpload=true;}};
 }
 const rows=[]; const check=(v)=>{if(!v)throw Error("assert");};const reject=async fn=>{let failed=false;try{await fn();}catch{failed=true;}check(failed);};
 const run=async(name,fn)=>{try{await fn();rows.push({name,pass:true});}catch(e){rows.push({name,pass:false,error:e.message});}};
 await run("version only, fixture baseline unchanged",async()=>{let f=fake();let r=await register(f.api,"fixture",WORKER_SHA,"fake");check(r.candidate===cid&&f.stats().uploads===1&&!f.stats().deploys.length&&f.stats().active===BASE);});
 await run("rejects unexpected traffic after version upload", async () => {
  const fixture = fake();
  const upload = fixture.api.upload;
  fixture.api.upload = async (...args) => {
   const result = await upload(...args);
   fixture.setActive(other);
   return result;
  };
  await assert.rejects(
   () => register(fixture.api, "fixture", WORKER_SHA, "fake"),
   { message: "unexpected deployment change; HOLD" },
  );
  assert.equal(fixture.stats().uploads, 1);
  assert.equal(fixture.stats().active, other);
  assert.deepEqual(fixture.stats().deploys, []);
 });
 await run("bad digest",async()=>{let f=fake();await reject(()=>register(f.api,"fixture","bad","fake"));check(!f.stats().uploads);});
 await run("missing read token",async()=>{let f=fake();await reject(()=>register(f.api,"fixture",WORKER_SHA,""));check(!f.stats().uploads);});
 await run("unexpected traffic",async()=>{let f=fake();f.setActive(other);await reject(()=>register(f.api,"fixture",WORKER_SHA,"fake"));check(!f.stats().uploads);});
 await run("latest version differs",async()=>{let f=fake();f.setLatest(other);await reject(()=>register(f.api,"fixture",WORKER_SHA,"fake"));check(!f.stats().uploads);});
 await run("preview enabled",async()=>{let f=fake();f.setPreview();await reject(()=>register(f.api,"fixture",WORKER_SHA,"fake"));check(!f.stats().uploads);});
 await run("ambiguous upload never repeated",async()=>{let f=fake();f.setUnknownUpload();await reject(()=>register(f.api,"fixture",WORKER_SHA,"fake"));await reject(()=>register(f.api,"fixture",WORKER_SHA,"fake"));check(f.stats().uploads===1);});
 await run("successful bounded trial restores",async()=>{let f=fake();let r=await trial(f.api,cid,etag,async()=>{check(f.stats().active===cid);return "probe";});check(r.restored&&f.stats().deploys.join(",")===cid+","+BASE);});
 await run("probe failure restores",async()=>{let f=fake();await reject(()=>trial(f.api,cid,etag,async()=>{throw Error("probe");}));check(f.stats().active===BASE);});
 await run("ambiguous deployment restores",async()=>{let f=fake();f.setFail();await reject(()=>trial(f.api,cid,etag,async()=>{}));check(f.stats().active===BASE);});
 await run("wrong candidate etag",async()=>{let f=fake();f.setWrong();await reject(()=>trial(f.api,cid,etag,async()=>{}));check(!f.stats().deploys.length);});
 await run("recovery refuses unexpected deployment",async()=>{let f=fake();f.setActive(other);await reject(()=>recover(f.api,cid,etag));check(!f.stats().deploys.length);});
 await run("recovery idempotent",async()=>{let f=fake();check((await recover(f.api,cid,etag)).alreadyBase&&!f.stats().deploys.length);});
 await run("emergency recovery exact candidate",async()=>{let f=fake();f.setActive(cid);check((await recover(f.api,cid,etag)).restored&&f.stats().active===BASE);});
 return rows;
}
