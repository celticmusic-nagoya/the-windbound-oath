"use strict";
// FIPS 180-4; 1 MiB aligned slices, bounded state, never full file buffer.
async function twoHashFile(file,progress=()=>{},signal){
 const check=()=>{if(signal?.aborted){const e=new Error("照合を中止しました");e.name="AbortError";throw e;}};
 check();
 const limit=1024**3,chunk=1024**2;
 if(!Number.isSafeInteger(file?.size)||file.size<0||file.size>limit||typeof file.slice!=="function")throw Error("SHA照合の1 GiB上限またはファイル形式不正");
 const k=new Uint32Array([
  0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
  0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
  0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
  0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
  0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
  0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
  0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
  0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]);
 const h=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]),w=new Uint32Array(64);
 const rotr=(x,n)=>(x>>>n)|(x<<(32-n));
 function block(v,p){
  for(let i=0;i<16;i++)w[i]=v.getUint32(p+i*4,false);
  for(let i=16;i<64;i++){const x=w[i-15],y=w[i-2];w[i]=(w[i-16]+(rotr(x,7)^rotr(x,18)^(x>>>3))+w[i-7]+(rotr(y,17)^rotr(y,19)^(y>>>10)))>>>0;}
  let a=h[0],b=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],z=h[7];
  for(let i=0;i<64;i++){
   const t1=(z+(rotr(e,6)^rotr(e,11)^rotr(e,25))+((e&f)^(~e&g))+k[i]+w[i])>>>0;
   const t2=((rotr(a,2)^rotr(a,13)^rotr(a,22))+((a&b)^(a&c)^(b&c)))>>>0;
   z=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=a;a=(t1+t2)>>>0;
  }
  h[0]=(h[0]+a)>>>0;h[1]=(h[1]+b)>>>0;h[2]=(h[2]+c)>>>0;h[3]=(h[3]+d)>>>0;h[4]=(h[4]+e)>>>0;h[5]=(h[5]+f)>>>0;h[6]=(h[6]+g)>>>0;h[7]=(h[7]+z)>>>0;
 }
 const tail=new Uint8Array(128);let remainder=0;
 for(let offset=0;offset<file.size;offset+=chunk){
  check();
  const end=Math.min(offset+chunk,file.size),buf=await file.slice(offset,end).arrayBuffer();
  check();
  if(buf.byteLength!==end-offset)throw Error("分割読込みサイズ不一致");
  const v=new DataView(buf),complete=buf.byteLength-buf.byteLength%64;
  for(let p=0;p<complete;p+=64)block(v,p);
  remainder=buf.byteLength-complete;
  if(remainder)tail.set(new Uint8Array(buf,complete,remainder));
  progress(end,file.size);
  check();
 }
 check();
 tail[remainder]=0x80;
 const padding=remainder<56?64:128,bits=file.size*8,view=new DataView(tail.buffer);
 view.setUint32(padding-8,Math.floor(bits/4294967296),false);
 view.setUint32(padding-4,bits>>>0,false);
 for(let p=0;p<padding;p+=64)block(view,p);
 return Array.from(h,x=>x.toString(16).padStart(8,"0")).join("");
}
if(typeof module!=="undefined")module.exports={twoHashFile};
(() => {
if(typeof document==="undefined")return;
const REPO="celticmusic-nagoya/the-windbound-oath",LIMIT=1024**3,JSON_LIMIT=16384;
const get=id=>document.getElementById(id);
const zipInput=get("artifact-zip"),expected=get("artifact-digest"),verify=get("verify-artifact"),result=get("verify-result");
const preview=get("preview-zip"),cancel=get("artifact-sha-cancel");
const input=get("artifact-locator"),clear=get("artifact-locator-clear"),status=get("artifact-locator-status"),source=get("artifact-locator-source");
let generation=0,mode="manual",locator=null,busy=false,controller=null;
const id=n=>Number.isSafeInteger(n)&&n>0;
const label=s=>typeof s==="string"&&s.length>0&&s.length<=180&&!/[\x00-\x1f\x7f]/.test(s);
const time=s=>typeof s==="string"&&s.length<=40&&Number.isFinite(Date.parse(s));
function invalid(){throw Error("復元情報の形式・制作元・識別情報が不正です");}
function readLocator(x){
 if(!x||Array.isArray(x)||typeof x!=="object"||x.schema!=="two.studio.artifact-locator.v1"||x.repository!==REPO||
 !id(x.artifact_id)||!id(x.run_id)||!id(x.archive_bytes)||!label(x.name)||!label(x.head_branch)||
 typeof x.head_sha!=="string"||!/^[a-f0-9]{40}$/.test(x.head_sha)||!(x.archive_digest===null||typeof x.archive_digest==="string"&&/^sha256:[a-f0-9]{64}$/.test(x.archive_digest))||
 !time(x.metadata_observed_at)||!(x.created_at===null||time(x.created_at))||!(x.expires_at===null||time(x.expires_at))||
 x.preservation_status!=="UNVERIFIED"||x.byte_verification!=="NOT_RUN"||x.adoption!=="UNDETERMINED")invalid();
 const url="https://github.com/"+REPO+"/actions/runs/"+x.run_id+"/artifacts/"+x.artifact_id;
 if(x.original_artifact_url!==url)invalid();
 return {name:x.name,id:x.artifact_id,run:x.run_id,head:x.head_sha,bytes:x.archive_bytes,digest:x.archive_digest,observed:x.metadata_observed_at,expiry:x.expires_at,url};
}
function controls(){
 cancel.disabled=!busy||!!controller?.signal.aborted;
 zipInput.disabled=busy||preview.disabled;input.disabled=busy;clear.disabled=busy;
 expected.disabled=busy||mode!=="manual";
 verify.disabled=busy||mode==="loading"||mode==="invalid"||(mode==="locator"&&(!locator?.digest||locator.bytes>LIMIT));
}
// Global Studio anchor CSS sets display:block; enforce hidden state explicitly.
function hideSource(){source.hidden=true;source.style.display="none";source.removeAttribute("href");}
function manual(digest=""){
 ++generation;locator=null;mode="manual";input.value="";expected.value=digest;hideSource();status.textContent="復元情報未選択・手動SHA照合";result.textContent="未照合";controls();
}
clear.addEventListener("click",()=>{if(!busy)manual();});
cancel.addEventListener("click",()=>{if(!busy||!controller)return;controller.abort();cancel.disabled=true;result.textContent="照合中止処理中";});
window.addEventListener("studio-artifact-target",e=>{
 if(busy||preview.disabled)return;
 const digest=e.detail?.digest;
 if(typeof digest!=="string"||!(/^[a-f0-9]{64}$/.test(digest)||digest===""))return;
 zipInput.value="";zipInput.dispatchEvent(new Event("change"));manual(digest);
});
input.addEventListener("change",async()=>{
 if(busy)return;
 const token=++generation,f=input.files[0];
 locator=null;expected.value="";hideSource();result.textContent="未照合";
 if(!f){manual();return;}
 mode="loading";status.textContent="復元情報を検査中";controls();
 try{
  if(f.size===0||f.size>JSON_LIMIT)throw Error("JSONは16 KiB以内");
  const x=readLocator(JSON.parse(await f.text()));
  if(token!==generation)return;
  locator=x;mode="locator";expected.value=x.digest?x.digest.slice(7):"";
  source.href=x.url;source.hidden=false;source.style.removeProperty("display");
  const expiry=x.expiry?(Date.parse(x.expiry)<=Date.now()?"期限経過（取得可否未確認）":"記録期限 "+new Date(x.expiry).toLocaleString("ja-JP")):"期限不明";
  status.textContent="復元情報読込: "+x.name+" / Run "+x.run+" / Artifact "+x.id+" / HEAD "+x.head+" / "+x.bytes.toLocaleString("ja-JP")+" bytes / "+expiry+" / 記録時刻 "+x.observed+" / 発行者未認証・保全未確認"+(!x.digest?" / SHAなし：照合不可":x.bytes>LIMIT?" / 1 GiB上限超過：端末内照合不可":"");
 }catch(e){
  if(token!==generation)return;
  mode="invalid";status.textContent="復元情報読込失敗: "+e.message+"。クリアまたは正しいJSONを選択。";
 }finally{if(token===generation)controls();}
});
verify.addEventListener("click",async()=>{
 if(busy||zipInput.disabled||mode==="loading"||mode==="invalid")return;
 const file=zipInput.files[0],pin=mode==="locator"?locator:null;
 const digest=pin?pin.digest?.slice(7):expected.value.trim().toLowerCase().replace(/^sha256:/,"");
 if(!file||!digest||!/^[a-f0-9]{64}$/.test(digest)){result.textContent="ZIPと配布元SHA-256を指定してください";return;}
 if(file.size>LIMIT){result.textContent="1 GiB上限超過（SHA照合の上限）";return;}
 if(pin&&file.size!==pin.bytes){result.textContent="FAIL: 復元情報の容量と不一致 / "+file.size+" bytes（期待 "+pin.bytes+" bytes）";return;}
 if(!globalThis.crypto?.subtle){result.textContent="HTTPSまたはlocalhostが必要です";return;}
 busy=true;controller=new AbortController();controls();preview.disabled=true;result.textContent="照合中 0%";
 try{
  const hash=await twoHashFile(file,(done,total)=>{result.textContent="照合中 "+Math.floor(done/total*100)+"%（1 MiB分割）";},controller.signal);
  result.textContent=(hash===digest?(pin?"PASS: 復元情報の容量・SHA一致":"PASS: 指定digestと一致"):(pin?"FAIL: 復元情報のSHA不一致":"FAIL: 指定digestと不一致"))+" / "+file.name+" / "+hash+(pin?" / 記録とのバイト一致のみ・発行者認証／ZIP内部／保全／原本再読込／品質は未確認":" / 来歴・内容・品質は別途確認");
 }catch(e){result.textContent=e.name==="AbortError"?"照合中止・未検証":"照合失敗: "+e.message;}
 finally{busy=false;controller=null;preview.disabled=false;controls();}
});
zipInput.addEventListener("change",()=>{if(!busy)result.textContent="未照合";});
expected.addEventListener("input",()=>{if(!busy)result.textContent="未照合";});
hideSource();controls();
})();
