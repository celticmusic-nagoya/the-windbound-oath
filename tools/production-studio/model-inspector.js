"use strict";
function inspectGlb(buffer){
 const v=new DataView(buffer);if(v.byteLength<20||v.getUint32(0,true)!==0x46546c67||v.getUint32(4,true)!==2||v.getUint32(8,true)!==v.byteLength)throw Error("GLB 2.0 header invalid");
 let offset=12,doc=null;while(offset<v.byteLength){if(offset+8>v.byteLength)throw Error("Incomplete chunk header");const n=v.getUint32(offset,true),kind=v.getUint32(offset+4,true);offset+=8;if(n%4||n>v.byteLength-offset)throw Error("Invalid chunk length");if(doc===null){if(kind!==0x4e4f534a||n>8*1024*1024)throw Error("Invalid JSON chunk");doc=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(new Uint8Array(buffer,offset,n)));}offset+=n;}
 return summarizeGlbDocument(doc);
}
function summarizeGlbDocument(doc){
 if(!doc||doc.asset?.version!=="2.0")throw Error("Unsupported glTF asset");const extensions=doc.extensions||{},vrm=extensions.VRMC_vrm,old=extensions.VRM;return {format:vrm?"VRM 1.0":old?"VRM 0.x":"GLB",meshes:doc.meshes?.length||0,materials:doc.materials?.length||0,animations:doc.animations?.length||0,skins:doc.skins?.length||0,images:doc.images?.length||0,humanoidBones:vrm?Object.keys(vrm.humanoid?.humanBones||{}).length:old?(old.humanoid?.humanBones?.length||0):null,expressions:vrm?Object.keys(vrm.expressions?.preset||{}).length+Object.keys(vrm.expressions?.custom||{}).length:old?(old.blendShapeMaster?.blendShapeGroups?.length||0):null,externalResources:[...(doc.buffers||[]),...(doc.images||[])].some(x=>typeof x.uri==="string"&&!x.uri.startsWith("data:"))};
}
// Read only GLB headers and bounded JSON. BIN bytes and external resources are never fetched.
// Metadata counts are declarations, not geometry, SHA or rendering certification.
async function inspectGlbFile(file){
 if(!Number.isSafeInteger(file.size)||file.size<20||file.size>1024**3)throw Error("GLB metadata inspection size limit");
 const read=async(offset,n)=>{
  const buffer=await file.slice(offset,offset+n).arrayBuffer();
  if(buffer.byteLength!==n)throw Error("Incomplete chunk data");
  return buffer;
 };
 const h=new DataView(await read(0,12));
 if(h.getUint32(0,true)!==0x46546c67||h.getUint32(4,true)!==2||h.getUint32(8,true)!==file.size)throw Error("GLB 2.0 header invalid");
 let offset=12,doc=null,chunks=0;
 while(offset<file.size){
  if(++chunks>64||offset+8>file.size)throw Error("Invalid chunk headers");
  const header=new DataView(await read(offset,8));
  const n=header.getUint32(0,true),kind=header.getUint32(4,true);offset+=8;
  if(n%4||n>file.size-offset)throw Error("Invalid chunk length");
  if(chunks===1){
   if(kind!==0x4e4f534a||n>8*1024*1024)throw Error("Invalid JSON chunk");
   doc=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(await read(offset,n)));
  }else if(kind===0x4e4f534a)throw Error("Duplicate JSON chunk");
  offset+=n;
 }
 return summarizeGlbDocument(doc);
}
if(typeof document!=="undefined"){const input=document.getElementById("model-file"),out=document.getElementById("model-status");let generation=0;input.addEventListener("change",async()=>{const id=++generation,f=input.files[0];if(!f){out.textContent="未選択";return;}if(f.size>1024**3){out.textContent="構造概要検査の1 GiB上限超過";return;}out.textContent="検査中";try{const m=await inspectGlbFile(f);if(id!==generation)return;out.textContent=f.name+" / "+m.format+" / メッシュ "+m.meshes+" / 材質 "+m.materials+" / アニメーション "+m.animations+" / スキン "+m.skins+" / 画像 "+m.images+(m.humanoidBones===null?"":" / humanoid宣言 "+m.humanoidBones+" / 表情宣言 "+m.expressions)+" / "+(m.externalResources?"外部参照あり（取得しない）":"外部参照なし")+" / 構造概要のみ・BIN内容・SHA・描画未検証"+(f.size>100*1024*1024?" / 100 MiB超のため描画なし":"");}catch(e){if(id===generation)out.textContent="検査失敗: "+e.message;}});}

// Local byte identity check for native transfer. No parsing, rendering, uploading or network fetch.
(() => {
 if(typeof document==="undefined")return;
 const host=document.getElementById("model-status");if(!host)return;
 const make=(tag,text)=>{const el=document.createElement(tag);el.textContent=text;return el;};
 const panel=make("section","");panel.id="native-sha-panel";panel.className="tile";
 panel.append(make("h3","VRoid・VRM・Blender原本のSHA-256照合"),make("p","取得済み原本と、信頼できる生成／保全記録のSHAを端末内で照合します。形式・ライセンス・再読込・G1〜G4は別途検証。SHA照合最大1 GiB（1 MiB分割）。描画は従来どおり100 MiBまで。ファイル送信なし。"));
 const source=make("a","VRM→Blender移行担当 PR #570");source.href="https://github.com/celticmusic-nagoya/the-windbound-oath/pull/570";source.rel="noopener noreferrer";panel.append(source);
 const file=make("input","");file.id="native-sha-file";file.type="file";file.accept=".vroid,.vrm,.blend,.glb";
 const fileLabel=make("label","照合するモデル原本");fileLabel.htmlFor=file.id;
 const expected=make("input","");expected.id="native-sha-expected";expected.type="text";expected.autocomplete="off";expected.spellcheck=false;expected.style.maxWidth="100%";
 const label=make("label","記録されたSHA-256");label.htmlFor=expected.id;
 const verify=make("button","原本を端末内で照合");verify.id="native-sha-verify";verify.type="button";
 const cancel=make("button","照合を中止");cancel.type="button";cancel.id="native-sha-cancel";cancel.disabled=true;
 const out=make("p","未照合");out.id="native-sha-result";out.setAttribute("role","status");out.style.overflowWrap="anywhere";
 panel.append(fileLabel,file,label,expected,verify,cancel,out);host.before(panel);
 let busy=false,controller=null;
 cancel.addEventListener("click",()=>{if(!busy||!controller)return;controller.abort();cancel.disabled=true;out.textContent="照合中止処理中";});
 const reset=()=>{out.textContent="未照合";};file.addEventListener("change",reset);expected.addEventListener("input",reset);
 verify.addEventListener("click",async()=>{
  if(busy)return;
  const f=file.files[0],digest=expected.value.trim().toLowerCase().replace(/^sha256:/,"");
  if(!f||!(/\.(vroid|vrm|blend|glb)$/i.test(f.name))||!/^[0-9a-f]{64}$/.test(digest)){out.textContent="対象形式のファイルとSHA-256を指定してください";return;}
  if(f.size>1024**3||f.size===0){out.textContent="空ファイルまたは1 GiB上限超過";return;}
  if(!globalThis.crypto?.subtle){out.textContent="HTTPSまたはlocalhostが必要です";return;}
  busy=true;controller=new AbortController();cancel.disabled=false;file.disabled=expected.disabled=verify.disabled=true;out.textContent="照合中";
  try{const hash=await twoHashFile(f,(done,total)=>{out.textContent="照合中 "+Math.floor(done/total*100)+"%（1 MiB分割）";},controller.signal);
   out.textContent=(hash===digest?"PASS: 指定SHA一致":"FAIL: 指定SHA不一致")+" / "+f.name+" / "+f.size+" bytes / "+hash+" / バイト照合のみ・再読込未検証";
  }catch(e){out.textContent=e.name==="AbortError"?"照合中止・未検証":"照合失敗: "+e.message;}
  finally{busy=false;controller=null;cancel.disabled=true;file.disabled=expected.disabled=verify.disabled=false;}
 });
})();
