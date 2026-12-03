(() => {
"use strict";
const get=id=>document.getElementById(id);
const inputs=["audio-source","audio-candidate","audio-receipt"].map(get);
const players=["audio-a","audio-b"].map(get);
const check=get("audio-check"), clear=get("audio-clear"), status=get("audio-status"), results=get("audio-results");
const loudInput=get("audio-loudness"),level=get("audio-match-level"),loudResults=get("audio-loudness-results"),loudStatus=get("audio-loudness-status"),gainStatus=get("audio-gain-status");
const mode=get("audio-mode"), musicInputs=[get("audio-music-a"),get("audio-music-b")], allInputs=[...inputs,loudInput,...musicInputs];
const MUSIC=[
 {name:"A01",archiveBytes:412600,archiveSha:"6c2125a6cdc89c73f249786f6e83aea3d6da26fdab716185fc59bd1129476e62",bytes:408435,sha:"00ffc1e7c44bb5b44549a1464f170965985a082229820cca3eefc483ef8f3136",integrated_lufs:-17.02,true_peak_dbtp:-8.57,loudness_range_lu:1.4},
 {name:"A02",archiveBytes:360993,archiveSha:"98037f0f425e478fbaba510da1e044ef685e4a593dabb60b7432323bb1043288",bytes:356433,sha:"41769209ea7e6fd679c6c117de0834fc09d397c3cc991ec6bceb4cbc1e62bf52",integrated_lufs:-17.20,true_peak_dbtp:-9.06,loudness_range_lu:1.3}
];
let generation=0, urls=[], last=0, gains=null, audioContext=null, gainNodes=null;
const hex=/^[a-f0-9]{64}$/;
function invalid(message){throw new Error(message);}
function reset(){
  generation++;
  gains=null;level.checked=false;level.disabled=true;loudResults.hidden=true;loudStatus.textContent="追加測定記録なし";gainStatus.textContent="補正なし";
  if(gainNodes)for(const n of gainNodes)n.gain.value=1;
  for(const a of players){a.pause();a.loop=false;a.removeAttribute("src");a.load();}
  for(const url of urls)URL.revokeObjectURL(url);
  urls=[];last=0;results.hidden=true;check.disabled=false;
  status.textContent="未照合";
}
function pcm(buffer){
  const v=new DataView(buffer), size=v.byteLength;
  const tag=(p)=>String.fromCharCode(...new Uint8Array(buffer,p,4));
  if(size<44||tag(0)!=="RIFF"||tag(8)!=="WAVE"||v.getUint32(4,true)+8!==size)invalid("WAV形式不正");
  let fmt=null,data=null;
  for(let p=12;p<size;){
    if(p+8>size)invalid("WAVチャンク不正");
    const type=tag(p),n=v.getUint32(p+4,true),start=p+8,end=start+n;
    if(end+(n%2)>size)invalid("WAVチャンク欠損");
    if(type==="fmt "){
      if(fmt||n<16)invalid("WAV fmt不正");
      fmt={format:v.getUint16(start,true),channels:v.getUint16(start+2,true),sample_rate:v.getUint32(start+4,true),byteRate:v.getUint32(start+8,true),align:v.getUint16(start+12,true),bits:v.getUint16(start+14,true)};
    }else if(type==="data"){
      if(data)invalid("重複dataチャンク");
      data={start,end,n};
    }
    p=end+(n%2);
  }
  if(!fmt||!data||fmt.format!==1||![1,2].includes(fmt.channels)||fmt.sample_rate!==48000||fmt.bits!==16||fmt.align!==2*fmt.channels||fmt.byteRate!==48000*fmt.align||data.n%fmt.align!==0)invalid("PCM16 / 48kHz / mono・stereo が必要");
  const frames=data.n/fmt.align;
  if(frames<1||frames>48000*120)invalid("音声の長さは120秒以内");
  let peak=0,energy=0,clips=0;
  for(let p=data.start;p<data.end;p+=2){const x=v.getInt16(p,true);peak=Math.max(peak,Math.abs(x));energy+=x*x;clips+=Number(x===32767||x===-32768);}
  const db=x=>x?20*Math.log10(x/32768):null;
  return {channels:fmt.channels,sample_rate:fmt.sample_rate,frames,sample_peak_dbfs:db(peak),rms_dbfs:db(Math.sqrt(energy/(data.n/2))),full_scale_samples:clips};
}
function matchMetrics(actual,record){
  if(!record||typeof record!=="object")invalid("測定記録なし");
  for(const k of ["channels","sample_rate","frames","full_scale_samples"])if(actual[k]!==record[k])invalid("測定記録不一致: "+k);
  for(const k of ["sample_peak_dbfs","rms_dbfs"]){
    if(actual[k]===null?record[k]!==null:!Number.isFinite(record[k])||Math.abs(actual[k]-record[k])>0.005)invalid("測定記録不一致: "+k);
  }
}
const hash=async b=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",b)),x=>x.toString(16).padStart(2,"0")).join("");
function metrics(m){
  const db=x=>x===null?"無音":x.toFixed(2)+" dBFS";
  return (m.frames/m.sample_rate).toFixed(3)+" 秒 / "+m.channels+"ch / 48kHz｜Peak "+db(m.sample_peak_dbfs)+"｜RMS "+db(m.rms_dbfs)+"｜フルスケール "+m.full_scale_samples;
}
for(const input of allInputs)input.addEventListener("change",reset);
function setMode(){reset();const music=mode.value==="music";get("audio-wav-inputs").hidden=music;get("audio-music-inputs").hidden=!music;get("audio-a-title").textContent=music?"A｜A01":"A｜原本";get("audio-b-title").textContent=music?"B｜A02":"B｜加工候補";}
mode.addEventListener("change",()=>{for(const input of allInputs)input.value="";setMode();});
clear.addEventListener("click",()=>{reset();for(const input of allInputs)input.value="";});
setMode();
// Only the exact reviewed archive is eligible for extraction. No general ZIP upload or filesystem writes.
async function pinnedOpus(file,pin){
  if(!file||![pin.bytes,pin.archiveBytes].includes(file.size))invalid(pin.name+" ファイルサイズ不一致");
  const b=await file.arrayBuffer(), digest=await hash(b);
  let data=b;
  if(digest===pin.archiveSha&&file.size===pin.archiveBytes){
    const v=new DataView(b),size=v.byteLength;
    let e=size-22;
    while(e>=Math.max(0,size-65557)){if(v.getUint32(e,true)===0x06054b50&&e+22+v.getUint16(e+20,true)===size)break;e--;}
    if(e<Math.max(0,size-65557))invalid("ZIP終端不正");
    const count=v.getUint16(e+10,true),start=v.getUint32(e+16,true),end=start+v.getUint32(e+12,true);
    if(v.getUint16(e+4,true)||v.getUint16(e+6,true)||count!==v.getUint16(e+8,true)||count<1||count>16||end>e)invalid("ZIP中央ディレクトリ不正");
    let p=start,found=null;
    for(let i=0;i<count;i++){
      if(p+46>end||v.getUint32(p,true)!==0x02014b50)invalid("ZIP項目不正");
      const flags=v.getUint16(p+8,true),method=v.getUint16(p+10,true),crc=v.getUint32(p+16,true),packed=v.getUint32(p+20,true),n=v.getUint32(p+24,true),nl=v.getUint16(p+28,true),next=p+46+nl+v.getUint16(p+30,true)+v.getUint16(p+32,true),off=v.getUint32(p+42,true);
      if(next>end)invalid("ZIP項目範囲不正");
      const name=new TextDecoder().decode(new Uint8Array(b,p+46,nl));p=next;
      if(name!=="delivery.ogg")continue;
      if(found||flags&1||![0,8].includes(method)||n!==pin.bytes||packed>pin.archiveBytes||off+30>start||v.getUint32(off,true)!==0x04034b50||v.getUint16(off+8,true)!==method)invalid("ZIP音声項目不正");
      const pos=off+30+v.getUint16(off+26,true)+v.getUint16(off+28,true);
      if(pos+packed>start||method===0&&packed!==n)invalid("ZIP音声範囲不正");
      const bytes=new Uint8Array(b,pos,packed);
      const blob=method===0?new Blob([bytes]):await inflateBounded(bytes,n);
      const unpacked=await blob.arrayBuffer();
      if(unpacked.byteLength!==n||crc32(new Uint8Array(unpacked))!==crc)invalid("ZIP音声CRC不一致");
      found=unpacked;
    }
    if(p!==end||!found)invalid("ZIP音声項目なし");
    data=found;
  }else if(digest!==pin.sha||file.size!==pin.bytes)invalid(pin.name+" SHA-256不一致");
  if(data.byteLength!==pin.bytes||await hash(data)!==pin.sha||new TextDecoder().decode(new Uint8Array(data,0,4))!=="OggS")invalid(pin.name+" Ogg SHA-256不一致");
  return data;
}
async function compareMusic(token){
  const buffers=await Promise.all(musicInputs.map((input,i)=>pinnedOpus(input.files[0],MUSIC[i])));
  if(token!==generation)return;
  urls=buffers.map(x=>URL.createObjectURL(new Blob([x],{type:"audio/ogg; codecs=opus"})));
  players.forEach((p,i)=>{p.loop=true;p.src=urls[i];});
  get("audio-meta").textContent="リルド村・昼｜A01 / A02｜未採用候補";
  for(let i=0;i<2;i++)get(i?"audio-b-metrics":"audio-a-metrics").textContent="24.000 秒 / 2ch / 48kHz｜Ogg Opus "+MUSIC[i].bytes.toLocaleString("ja-JP")+" B";
  showLoudness({before:MUSIC[0],after:MUSIC[1],delta_lufs:MUSIC[1].integrated_lufs-MUSIC[0].integrated_lufs});
  loudStatus.textContent="既知成果物のSHA一致。表示は検証済みActions測定値（再測定なし）。";
  results.hidden=false;status.textContent="照合 PASS：A01・A02 Opus SHA 2/2（端末内）";
}
check.addEventListener("click",async()=>{
  reset();const token=generation;check.disabled=true;status.textContent="端末内で照合中";
  try{
    if(mode.value==="music"){if(!globalThis.crypto?.subtle)invalid("HTTPSまたはlocalhostで開いてください");await compareMusic(token);return;}
    const [a,b,r]=inputs.map(i=>i.files[0]);
    if(!a||!b||!r)invalid("3ファイルを選択してください");
    if([a,b].some(f=>f.size<44||f.size>24*1024**2)||r.size<2||r.size>64*1024)invalid("ファイルサイズ上限を超えています");
    if(!globalThis.crypto?.subtle)invalid("HTTPSまたはlocalhostで開いてください");
    const receiptBytes=await r.arrayBuffer();
    const receipt=JSON.parse(new TextDecoder().decode(receiptBytes));
    if(receipt.schema!=="two.audio.candidate.v1"||receipt.candidate_only!==true||!hex.test(receipt.source_sha256)||!hex.test(receipt.output_sha256)||typeof receipt.preset!=="string"||receipt.preset.length>80||typeof receipt.backend!=="string"||receipt.backend.length>300)invalid("候補receipt形式不正");
    const [ab,bb]=await Promise.all([a.arrayBuffer(),b.arrayBuffer()]);
    const [ah,bh]=await Promise.all([hash(ab),hash(bb)]);
    if(ah!==receipt.source_sha256||bh!==receipt.output_sha256)invalid("SHA-256不一致");
    const am=pcm(ab),bm=pcm(bb);
    matchMetrics(am,receipt.before);matchMetrics(bm,receipt.after);
    if(am.channels!==bm.channels||am.frames!==bm.frames||am.sample_peak_dbfs===null||bm.sample_peak_dbfs===null||bm.sample_peak_dbfs> -1||bm.full_scale_samples!==0)invalid("候補の基本QA不一致");
    let loud=null,loudError=null;
    if(loudInput.files[0]){
      try{
        const f=loudInput.files[0];
        if(f.size<2||f.size>128*1024)invalid("測定記録サイズ不正");
        loud=selectLoudness(JSON.parse(await f.text()),await hash(receiptBytes),ah,bh,am,bm);
      }catch(e){loudError=e instanceof Error?e.message:"不明なエラー";}
    }
    if(token!==generation)return;
    if(loud)showLoudness(loud);else if(loudError)loudStatus.textContent="追加測定記録を拒否："+loudError;
    urls=[ab,bb].map(x=>URL.createObjectURL(new Blob([x],{type:"audio/wav"})));
    players.forEach((p,i)=>{p.src=urls[i];});
    get("audio-meta").textContent="未採用候補｜"+receipt.preset+"｜"+receipt.backend;
    get("audio-a-metrics").textContent=metrics(am);get("audio-b-metrics").textContent=metrics(bm);
    results.hidden=false;status.textContent="照合 PASS：原本・候補 SHA 2/2、PCM測定一致（端末内）";
  }catch(e){if(token===generation){status.textContent="照合失敗："+(e instanceof Error?e.message:"不明なエラー");results.hidden=true;}}
  finally{if(token===generation)check.disabled=false;}
});
function selectLoudness(report,rh,ah,bh,am,bm){
  let item=report;
  if(report?.schema==="two.audio.packet-inspection.v1"){
    if(report.candidate_only!==true||!report.pairs||typeof report.pairs!=="object"||Array.isArray(report.pairs))invalid("packet形式不正");
    const rows=Object.values(report.pairs);
    if(rows.length>16)invalid("packet組数上限");
    const matched=rows.filter(x=>x?.source_receipt_sha256===rh&&x?.before?.sha256===ah&&x?.after?.sha256===bh);
    if(!matched.length)invalid("一致する測定記録なし");
    // warm and warm-repeat may be byte-identical; reject any conflicting duplicate.
    if(matched.some(x=>JSON.stringify(x)!==JSON.stringify(matched[0])))invalid("測定記録が競合");
    item=matched[0];
  }
  if(item?.schema!=="two.audio.loudness-inspection.v1"||item.candidate_only!==true||item.source_receipt_sha256!==rh||item.before?.sha256!==ah||item.after?.sha256!==bh||item.qa?.sha_pcm!=="PASS"||item.qa?.lufs!=="MEASURED"||item.qa?.true_peak!=="MEASURED")invalid("測定記録の来歴不一致");
  for(const [m,p] of [[item.before,am],[item.after,bm]]){
    matchMetrics(p,m.pcm);
    if(!Number.isFinite(m.integrated_lufs)||m.integrated_lufs< -70||m.integrated_lufs>10||!Number.isFinite(m.true_peak_dbtp)||m.true_peak_dbtp< -100||m.true_peak_dbtp>10||!Number.isFinite(m.loudness_range_lu)||m.loudness_range_lu<0||m.loudness_range_lu>100)invalid("ラウドネス値不正");
  }
  const a=item.before.integrated_lufs,b=item.after.integrated_lufs;
  if(!Number.isFinite(item.delta_lufs)||Math.abs(item.delta_lufs-(b-a))>0.011)invalid("LUFS差分不一致");
  return item;
}
function showLoudness(item){
  const a=item.before,b=item.after;
  const describe=m=>m.integrated_lufs.toFixed(2)+" LUFS / "+m.true_peak_dbtp.toFixed(2)+" dBTP / LRA "+m.loudness_range_lu.toFixed(2)+" LU";
  get("audio-loudness-a").textContent="A｜"+describe(a);
  get("audio-loudness-b").textContent="B｜"+describe(b);
  get("audio-loudness-delta").textContent="B−A： "+item.delta_lufs.toFixed(2)+" LU｜LRAは短音源での参考値";
  const target=Math.min(a.integrated_lufs,b.integrated_lufs);
  gains=[target-a.integrated_lufs,target-b.integrated_lufs];
  loudResults.hidden=false;
  level.disabled=gains.some(x=>x< -24);
  loudStatus.textContent="測定記録との紐付け一致（SHA・PCM）。発行者認証・再測定なし。";
  gainStatus.textContent=level.disabled?"音量差が24 LUを超えるため補正不可":"補正なし";
}
level.addEventListener("change",async()=>{
  const token=generation;
  if(!gains||level.disabled)return;
  try{
    if(level.checked){
      if(!audioContext){
        const AC=window.AudioContext||window.webkitAudioContext;
        if(!AC)invalid("Web Audio未対応");
        audioContext=new AC();
        gainNodes=players.map(p=>{const source=audioContext.createMediaElementSource(p),g=audioContext.createGain();source.connect(g);g.connect(audioContext.destination);return g;});
      }
      await audioContext.resume();
      if(token!==generation||!level.checked)return;
      if(audioContext.state!=="running")invalid("AudioContextを開始できません");
      gains.forEach((db,i)=>{gainNodes[i].gain.value=Math.pow(10,db/20);});
      gainStatus.textContent="試聴補正 A "+gains[0].toFixed(2)+" dB / B "+gains[1].toFixed(2)+" dB（減衰のみ）";
    }else{
      if(gainNodes)for(const n of gainNodes)n.gain.value=1;
      gainStatus.textContent="補正なし";
    }
  }catch(e){if(token===generation){level.checked=false;if(gainNodes)for(const n of gainNodes)n.gain.value=1;gainStatus.textContent="補正不可："+e.message;}}
});
players.forEach((p,i)=>p.addEventListener("play",()=>{last=i;players[1-i].pause();if(audioContext&&audioContext.state!=="running")audioContext.resume().catch(()=>{gainStatus.textContent="音声再生の再操作が必要";});}));
get("audio-switch").addEventListener("click",()=>{
  if(results.hidden)return;
  const prev=players[last],next=players[1-last],position=prev.currentTime;
  if(next.readyState<1||!Number.isFinite(next.duration)){status.textContent="音声の読み込み完了を待ってください";return;}
  prev.pause();next.currentTime=Math.min(position,next.duration);next.play().catch(()=>{status.textContent="再生できません。音声の再生ボタンを押してください";});
});
window.addEventListener("pagehide",reset);
})();

/* Private listening pack: exact-byte ZIP and audio checks, no network; optional local browser cache. */
(() => {
"use strict";
const anchor=document.getElementById("audio-mode");if(!anchor)return;
const pack={bytes:8341098,sha:"31e411ec200ad622af0d2cd1ca2bac3eb2f44d6937e6800d0f4ee36a7f08f6c9"};
const history={bytes:12273815,sha:"3fde66f823cdeef09237d4ff6969e1d27eb49517355baccf6438a234c72f5d83"};
// Explicitly publication-approved preview renditions only; never private masters.
const directCatalog=[{"file":"rilde-a01-vael.ogg","title":"Rilde Village — A01","bytes":408480,"sha":"52cd205c94864f570ba4b338102dbf818b356e38df1e696efbca20992fc5d82c","loop":true,"seconds":24,"credit":"by Yuki Vael"},{"file":"rilde-a02-vael.ogg","title":"Rilde Village — A02","bytes":356478,"sha":"8508922fea01543cd3051105d4e8ef4918b129b7dec3b806e9c05a38a4aec0b1","loop":true,"seconds":24,"credit":"by Yuki Vael"},{"file":"D09-The-Silver-Grove.ogg","title":"The Silver Grove","bytes":1282018,"sha":"4b3714d1e36335209ac2469248560b3df0e14c02f4ddca935dac2a1825f95beb","seconds":57.584625,"loop":false,"credit":"by Yuki Vael","credits":"CREDITS-D09-D18.txt"},{"file":"D11-The-Oath-at-Dawn.ogg","title":"The Oath at Dawn","bytes":1596892,"sha":"1e3b4f958140cb2d2b58dcc3f9e00a0c449df5999bc9bd92a3625da985b45406","seconds":73.11110416666666,"loop":false,"credit":"by Yuki Vael","credits":"CREDITS-D09-D18.txt"},{"file":"D12-The-Wandering-Green.ogg","title":"The Wandering Green","bytes":1870956,"sha":"98434d6d146c706a25f71af1481540b29ad05274fbef0b6f23409cd1a3bfad94","seconds":80,"loop":true,"credit":"by Yuki Vael","credits":"CREDITS-D09-D18.txt"},{"file":"D14-Beneath-the-Hollow.ogg","title":"Beneath the Hollow","bytes":1745817,"sha":"eb90bbd52cdfc2629d8a1930bbbb0e439ff4a95e119ea3359a8700ca0c973534","seconds":80,"loop":true,"credit":"by Yuki Vael","credits":"CREDITS-D09-D18.txt"},{"file":"D15-The-Broken-Crown.ogg","title":"The Broken Crown","bytes":1042585,"sha":"ff787fac124f8294640e029366ee22210da0c9b5a3e1389e57d19a023fb2aa8b","seconds":48,"loop":true,"credit":"by Yuki Vael","credits":"CREDITS-D09-D18.txt"},{"file":"D16-After-the-Storm.ogg","title":"After the Storm","bytes":548484,"sha":"9269f0b0aebe74b8c73a2c8de8fbfb90fca601dd07529e8f1dfa86ba8ed0aa97","seconds":26,"loop":false,"credit":"by Yuki Vael","credits":"CREDITS-D09-D18.txt"},{"file":"D17-The-Parting-Path.ogg","title":"The Parting Path","bytes":1550346,"sha":"842d07085f71779ef229eedf3239882ff307393b5f3faffe6eea52a1822717dc","seconds":67.95454166666667,"loop":false,"credit":"by Yuki Vael","credits":"CREDITS-D09-D18.txt"},{"file":"D18-The-Road-Home.ogg","title":"The Road Home","bytes":1820961,"sha":"41bf45be2ef16763bee729085e26653e765542be1fca0c9a24ebf98d27884d79","seconds":82.5,"loop":false,"credit":"by Yuki Vael","credits":"CREDITS-D09-D18.txt"},{"file":"D18-R02-B.ogg","title":"The Road Home — R02-B (Concert Harp Edition)","bytes":3149520,"sha":"94b9a920e90e43ea991f45544584417b7b8f670d02388216596633246d8b09a8","seconds":108.29089583333334,"loop":false,"credit":"by Yuki Vael","credits":"CREDITS-D09-D18.txt"}];
const extended={bytes:26528792,sha:"935faaccc8dc85431fb62e4b8179e4db3ff163af42ff78067a464a210f34e425"};
const recentReview={bytes:29022413,sha:"6928ecc6821f1c90c27b500ca0a13fa375d85568d13254d0cb00564464255f37"};
const d18Review={bytes:5427579,sha:"20454afb31d3c5d91d2cb898ca559c9abb2f185735767da1f51cc492dff5c594"};
const celticNordicReview={bytes:7206072,sha:"8c77c1784cba85365c5e8db30c543fbcd572922d04f6348f31cee7bfa1c6b7ea"};
const versions=[{...pack,key:"windbound-c48",label:"C48 標準版（10曲）",count:10},{...history,key:"windbound-c48-history",label:"C48 History Edition（12曲）",count:12},{...extended,key:"windbound-d10-local",label:"D10 拡張私用版（22曲）",count:22},{...recentReview,key:"two-review-20261202",label:"12月2日 新規制作レビュー（16候補）",count:16},{...d18Review,key:"two-d18-review-20261203",label:"12月3日 D18 比較レビュー（2候補）",count:2},{...celticNordicReview,key:"two-celtic-nordic-20261203",label:"ケルト・北欧 新曲比較（4候補）",count:4}];
const section=document.createElement("section");section.id="music-library";section.className="tile";section.setAttribute("aria-labelledby","music-library-title");
section.innerHTML='<h3 id="music-library-title">WINDBOUND｜楽曲ライブラリ</h3><p class="note">主題・フィールド・タイトル・イベント・戦闘曲の比較・遷移デモ。C48標準版（10曲）、History Edition（12曲）、D10拡張私用版（22曲）、12月2日新規制作レビュー（16候補・by Yuki Vael）、12月3日 D18 比較レビュー（2候補）、ケルト・北欧 新曲比較（4候補）に対応。最初の登録後、端末保存を選べば次回からZIP選択不要。音声の送信なし。未採用候補／公開権利・聴感評価は別途確認。</p><label for="music-pack">試聴用ZIP</label><input id="music-pack" type="file" accept=".zip,application/zip" style="max-width:100%"><div class="audio-actions"><button id="music-pack-load" type="button">照合して楽曲を読み込む</button><button id="music-pack-clear" type="button">クリア</button><button id="music-cache-delete" type="button">端末保存を削除</button></div><label for="music-cache-version">端末保存の版</label><select id="music-cache-version" style="width:100%;min-width:0"></select><p id="music-cache-status" role="status">保存状態を確認中</p><p class="note">保存は任意。このブラウザ・同一オリジンの領域にZIPを保存します。共有端末では保存しないでください。保存は暗号化・認証・バックアップではありません。</p><p id="music-pack-status" role="status">未読込</p><div id="music-pack-results" hidden><button id="music-cache-save" type="button">この端末に保存する</button><label for="music-track-a">A｜比較元</label><select id="music-track-a" style="width:100%;min-width:0"></select><label for="music-track-b">B｜比較候補</label><select id="music-track-b" style="width:100%;min-width:0"></select><div class="audio-actions"><button id="music-play-a" type="button">Aを試聴</button><button id="music-play-b" type="button">Bを試聴</button></div><p id="music-now" role="status"></p><audio id="music-player" controls preload="metadata" style="width:100%"></audio><p class="note">A/B比較では同じ長さの主題・戦闘曲・遷移デモの再生位置を引き継ぎます。一覧の曲切替は曲頭から。連続再生は選択カテゴリの末尾で停止します。通常はループ指定を維持します。保存しない場合はページを閉じると読み込みは解除されます。</p></div>';
const label=document.querySelector('label[for="audio-mode"]');(label||anchor).before(section);
const direct=document.createElement("section");direct.id="music-direct";direct.setAttribute("aria-labelledby","music-direct-title");
direct.innerHTML='<h4 id="music-direct-title">すぐに試聴</h4><p id="music-direct-status" role="status"></p><audio id="music-direct-player" controls preload="none" hidden style="width:100%"></audio><div id="music-direct-list" class="audio-actions" style="display:grid;gap:8px"></div>';
section.querySelector('label[for="music-pack"]').before(direct);
const directStatus=direct.querySelector("#music-direct-status"),directPlayer=direct.querySelector("audio"),directList=direct.querySelector("#music-direct-list");
function directReviewState(t){return t.file==="D18-R02-B.ogg"?"権利確認済み（CC0素材）・正式採用前":"Studio公開許可済み・正式採用前";}
function privateReviewState(t){
  if(t.file==="Across-the-Wind-R01.ogg")return "私用試聴・演奏品質HOLD・正式採用前";
  if(t.file==="D18-R02-A.ogg")return "公開不可（権利未確認・歴史的比較資料）・正式採用前";
  if(t.file==="D18-R01.ogg")return "非公開比較元・公開権利未確認・正式採用前";
  return "私用試聴・公開権利／採用状態は個別確認";
}
let directGeneration=0,directURL=null,directAbort=null,directTrack=null;
 function directLabel(t){return t.title+(t.credit?" — "+t.credit:"")+"｜"+directReviewState(t);}
 directPlayer.addEventListener("playing",()=>{if(directTrack&&directURL&&directPlayer.currentSrc===directURL&&!directPlayer.paused)directStatus.textContent=directLabel(directTrack)+"｜照合済み";});
function resetDirect(){directGeneration++;directAbort?.abort();directAbort=null;directPlayer.pause();directPlayer.removeAttribute("src");directPlayer.load();directPlayer.hidden=true;if(directURL)URL.revokeObjectURL(directURL);directURL=null;directTrack=null;if(miniSource===directPlayer)miniSource=null;updateMini();}
async function playDirect(t){
  resetDirect();const token=directGeneration,controller=new AbortController();directAbort=controller;
  const label=directLabel(t);
  directStatus.textContent=label+"｜取得・照合中";
  try{
    const response=await fetch(new URL("music-preview/"+t.file,location.href),{signal:controller.signal,credentials:"omit",redirect:"error"});
    require(response.ok,"音源を取得できません");
    const reader=response.body.getReader(),chunks=[];let size=0;
    while(true){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>t.bytes){await reader.cancel();throw Error("音源サイズ不一致");}chunks.push(value);}
    const blob=new Blob(chunks,{type:"audio/ogg; codecs=opus"});
    require(blob.size===t.bytes&&await hash(await blob.arrayBuffer())===t.sha,"音源SHA-256不一致");
    if(token!==directGeneration)return;
    directURL=URL.createObjectURL(blob);directPlayer.src=directURL;directPlayer.hidden=false;directPlayer.loop=t.loop===true;directTrack=t;miniSource=directPlayer;updateMini();
    directStatus.textContent=label+"｜照合済み";
    try{await directPlayer.play();}catch{if(token===directGeneration&&directPlayer.paused)directStatus.textContent=label+"｜照合済み・下の再生ボタンで開始してください";}
  }catch(e){if(token===directGeneration)directStatus.textContent=label+"｜再生できません："+e.message;}
  finally{if(token===directGeneration)directAbort=null;}
}
const eligible=directCatalog.filter(t=>t&&/^[a-zA-Z0-9_-]+\.ogg$/.test(t.file)&&/^[0-9a-f]{64}$/.test(t.sha)&&Number.isSafeInteger(t.bytes)&&t.bytes>0&&t.bytes<=16*1024*1024&&typeof t.title==="string"&&t.title.length>0);
directStatus.textContent=eligible.length?eligible.length+"曲｜曲名をタップして再生（ZIP不要・未採用候補）":"直接再生用の公開許可済み音源は未登録です。保存済みの私用音源は下から利用できます。";
for(const t of eligible){const button=document.createElement("button");button.type="button";button.textContent="▶ "+t.title+(t.credit?" — "+t.credit:"")+" ｜ "+directReviewState(t);button.style.cssText="min-height:48px;text-align:left;white-space:normal";button.addEventListener("click",()=>playDirect(t));directList.append(button);}
if(eligible.some(t=>t.credits==="CREDITS-D09-D18.txt")){
 const link=document.createElement("a");link.id="music-direct-credits";link.href="music-preview/CREDITS-D09-D18.txt";link.textContent="楽曲・録音素材のクレジット／ライセンス・加工内容";link.rel="noopener noreferrer";direct.append(link);
}
if(eligible.length){
  const fallback=document.createElement("details"),summary=document.createElement("summary");summary.textContent="私用ライブラリ（最大22曲）・初回登録・端末保存";fallback.append(summary);
  direct.after(fallback);for(const child of [...section.children].slice([...section.children].indexOf(fallback)+1))fallback.append(child);
}
const nav=document.querySelector(".studio-nav");
if(nav){const link=document.createElement("a");link.href="#music-library";link.textContent="楽曲ライブラリ";nav.append(link);}
const quick=document.createElement("div");quick.id="music-quick-list";quick.setAttribute("aria-label","楽曲一覧");
quick.style.cssText="display:grid;gap:8px;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));margin:12px 0";
const heading=document.createElement("h4");heading.textContent="楽曲一覧｜タップして試聴";
const controls=document.createElement("div");
controls.innerHTML='<label for="music-group">楽曲カテゴリ</label><select id="music-group" style="width:100%;min-width:0"><option value="">すべて</option></select><label><input id="music-sequential" type="checkbox"> 一覧を順番に再生（曲のループを解除）</label><div class="audio-actions"><button id="music-prev" type="button">前の曲</button><button id="music-next" type="button">次の曲</button></div><p id="music-count" role="status"></p>';
section.querySelector('label[for="music-track-a"]').before(controls,heading,quick);
const group=document.getElementById("music-group"),sequential=document.getElementById("music-sequential"),prev=document.getElementById("music-prev"),next=document.getElementById("music-next"),count=document.getElementById("music-count");
const mediaPanel=document.createElement("div");
mediaPanel.append(document.getElementById("music-now"),document.getElementById("music-player"));
controls.before(mediaPanel);
const get=id=>document.getElementById(id),input=get("music-pack"),load=get("music-pack-load"),status=get("music-pack-status"),results=get("music-pack-results"),player=get("music-player"),a=get("music-track-a"),b=get("music-track-b"),now=get("music-now");
let gen=0,tracks=[],active=-1,urls=[],verifiedZip=null,verifiedVersion=null;
const save=get("music-cache-save"),forget=get("music-cache-delete"),cacheStatus=get("music-cache-status");
// One shared mini controller; no second audio element, download or persistent history.
const mini=document.createElement("aside");mini.id="studio-mini-player";mini.hidden=true;mini.setAttribute("aria-label","楽曲ミニプレイヤー");
mini.innerHTML='<div class="mini-info"><span class="mini-kicker">NOW PLAYING / 試聴候補</span><a id="mini-track" href="#music-library"></a></div><button type="button" id="mini-toggle" aria-label="再生">▶</button><button type="button" id="mini-dismiss" aria-label="停止して閉じる">×</button><div id="mini-review-state"></div><div class="mini-timeline"><span id="mini-elapsed">0:00</span><input id="mini-seek" type="range" min="0" max="1" step="0.1" value="0" aria-label="再生位置"><span id="mini-duration">0:00</span></div>';
document.body.append(mini);
const miniTitle=get("mini-track"),miniReviewState=get("mini-review-state"),miniToggle=get("mini-toggle"),miniDismiss=get("mini-dismiss"),miniSeek=get("mini-seek"),miniElapsed=get("mini-elapsed"),miniDuration=get("mini-duration");
let miniSource=null;
function timeLabel(seconds){const s=Math.max(0,Math.floor(Number.isFinite(seconds)?seconds:0));return Math.floor(s/60)+":"+String(s%60).padStart(2,"0");}
function updateMini(){
 const p=miniSource,t=p===directPlayer?directTrack:p===player?tracks[active]:null;
 const visible=Boolean(p&&t&&p.getAttribute("src"));
 mini.hidden=!visible;document.body.classList.toggle("has-mini-player",visible);
 if(!visible)return;
 const duration=Number.isFinite(p.duration)&&p.duration>0?p.duration:0;
 miniTitle.textContent=t.title+(p===directPlayer&&t.credit?" — "+t.credit:"");miniTitle.title=miniTitle.textContent;miniReviewState.textContent=p===directPlayer?directReviewState(t):privateReviewState(t);miniToggle.textContent=p.paused?"▶":"Ⅱ";miniToggle.setAttribute("aria-label",p.paused?"再生":"一時停止");
 miniSeek.disabled=!duration;miniSeek.max=String(duration||1);miniSeek.value=String(Math.min(p.currentTime,duration));miniElapsed.textContent=timeLabel(p.currentTime);miniDuration.textContent=timeLabel(duration);
}
for(const p of [directPlayer,player]){
 for(const event of ["pause","timeupdate","durationchange","loadedmetadata","ended","emptied","seeked"])p.addEventListener(event,()=>{if(miniSource===p)updateMini();});
 p.addEventListener("play",()=>{miniSource=p;updateMini();});
}
miniToggle.addEventListener("click",async()=>{const p=miniSource;if(!p)return;if(!p.paused){p.pause();return;}try{await p.play();}catch{updateMini();}});
miniDismiss.addEventListener("click",()=>{miniSource?.pause();miniSource=null;updateMini();});
miniSeek.addEventListener("input",()=>{if(miniSource&&Number.isFinite(miniSource.duration)&&miniSource.duration>0){miniSource.currentTime=Number(miniSeek.value);updateMini();}});
miniTitle.addEventListener("click",e=>{if(e.ctrlKey||e.metaKey||e.altKey||e.shiftKey)return;e.preventDefault();document.querySelector('.studio-nav a[href="#music-library"]')?.click();});
const DB="two-studio-music-cache-v1", STORE="review-packs";
const versionSelect=get("music-cache-version");for(const v of versions){const o=document.createElement("option");o.value=v.key;o.textContent=v.label;versionSelect.append(o);}
let cacheBusy=false;
function cacheControls(){save.disabled=cacheBusy||!verifiedZip;forget.disabled=cacheBusy;versionSelect.disabled=cacheBusy;}
async function cacheOp(mode,operation){
  if(!globalThis.indexedDB)throw Error("端末保存非対応");
  const db=await new Promise((resolve,reject)=>{const r=indexedDB.open(DB,1);r.onupgradeneeded=()=>r.result.createObjectStore(STORE);r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);r.onblocked=()=>reject(Error("保存領域を開けません"));});
  try{return await new Promise((resolve,reject)=>{const tx=db.transaction(STORE,mode),r=operation(tx.objectStore(STORE));tx.oncomplete=()=>resolve(r.result);tx.onabort=()=>reject(tx.error||Error("保存処理中断"));tx.onerror=()=>reject(tx.error||Error("保存処理失敗"));});}finally{db.close();}
}
async function cacheTask(work){if(cacheBusy)return;cacheBusy=true;cacheControls();try{await work();}catch(e){cacheStatus.textContent="端末保存を利用できません："+(e?.message||"不明なエラー");}finally{cacheBusy=false;cacheControls();}}
const hash=async data=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",data)),x=>x.toString(16).padStart(2,"0")).join("");
function require(ok,msg){if(!ok)throw Error(msg);}
function reset(){quick.replaceChildren();group.replaceChildren(new Option("すべて",""));sequential.checked=false;count.textContent="";prev.disabled=true;next.disabled=true;gen++;verifiedZip=null;verifiedVersion=null;cacheControls();player.pause();player.removeAttribute("src");player.load();urls.forEach(URL.revokeObjectURL);urls=[];tracks=[];active=-1;a.replaceChildren();b.replaceChildren();results.hidden=true;load.disabled=false;status.textContent="未読込";now.textContent="";if(miniSource===player)miniSource=null;updateMini();}
function storedEntries(buffer,count){
  const v=new DataView(buffer),dec=new TextDecoder("utf-8",{fatal:true}),end=v.byteLength-22,entries=new Map();
  require(end>=0&&v.getUint32(end,true)===0x06054b50&&v.getUint16(end+20,true)===0,"ZIP終端不正");
  const central=v.getUint32(end+16,true);require(central<=end&&v.getUint32(end+12,true)===end-central&&v.getUint16(end+8,true)===count+2&&v.getUint16(end+10,true)===count+2&&!v.getUint16(end+4,true)&&!v.getUint16(end+6,true),"ZIP構造不正");
  let p=0;while(p<central){require(p+30<=central&&v.getUint32(p,true)===0x04034b50,"ZIP項目不正");const flags=v.getUint16(p+6,true),method=v.getUint16(p+8,true),n=v.getUint32(p+22,true),nl=v.getUint16(p+26,true),start=p+30+nl+v.getUint16(p+28,true);require(!(flags&9)&&method===0&&n===v.getUint32(p+18,true)&&start+n<=central&&nl>0&&nl<=128,"ZIP範囲不正");const name=dec.decode(new Uint8Array(buffer,p+30,nl));require(/^[A-Za-z0-9_.-]+$/.test(name)&&!entries.has(name),"ZIP名不正");entries.set(name,buffer.slice(start,start+n));p=start+n;}
  require(p===central&&entries.size===count+2,"ZIP項目数不正");return entries;
}
async function importPack(file,token){
  require(globalThis.crypto?.subtle,"HTTPSまたはlocalhostで開いてください");const possible=versions.filter(v=>file&&file.size===v.bytes);require(possible.length,"対応する試聴ZIPを選択してください（サイズ不一致）");
  const data=await file.arrayBuffer(),digest=await hash(data),version=possible.find(v=>v.sha===digest);require(version,"ZIP SHA-256不一致");const entries=storedEntries(data,version.count),catalog=JSON.parse(new TextDecoder().decode(entries.get("catalog.json")));
  require(Array.isArray(catalog)&&catalog.length===version.count,"楽曲一覧不正");const verified=[];for(const t of catalog){const bytes=entries.get(t.file);require(bytes&&bytes.byteLength===t.bytes&&await hash(bytes)===t.sha&&new TextDecoder().decode(bytes.slice(0,4))==="OggS","音源SHA不一致");verified.push({ ...t,bytes });}
  if(token!==gen)return;
  verifiedZip=new Blob([data],{type:"application/zip"});verifiedVersion=version;versionSelect.value=version.key;cacheControls();tracks=verified;urls=tracks.map(t=>URL.createObjectURL(new Blob([t.bytes],{type:"audio/ogg; codecs=opus"})));
  for(let i=0;i<tracks.length;i++){const t=tracks[i];for(const select of [a,b]){const option=document.createElement("option");option.value=String(i);option.textContent=t.title+" / "+t.seconds.toFixed(1)+"秒 ｜ "+privateReviewState(t);select.append(option);}}
  for(let i=0;i<tracks.length;i++){
    const t=tracks[i],button=document.createElement("button");
    button.type="button";button.dataset.trackIndex=String(i);button.setAttribute("aria-pressed","false");
    button.style.cssText="min-height:48px;text-align:left;white-space:normal;overflow-wrap:anywhere";
    button.textContent="▶ "+t.title+" ｜ "+t.group+" ・ "+t.seconds.toFixed(1)+"秒 ｜ "+privateReviewState(t);
    button.addEventListener("click",()=>choose(i,{restart:true}));quick.append(button);
  }
  for(const name of new Set(tracks.map(t=>t.group)))group.add(new Option(name,name));
  updateList();const compactReview=version.key==="two-review-20261202"||version.key==="two-d18-review-20261203"||version.key==="two-celtic-nordic-20261203";a.value=compactReview?"0":"4";b.value=compactReview?"1":"8";results.hidden=false;const disclosure=input.closest("details");if(disclosure)disclosure.open=true;status.textContent="照合 PASS："+version.count+"/"+version.count+"音源（端末内）｜"+version.label;
}
function visibleIndices(){return tracks.map((t,i)=>i).filter(i=>!group.value||tracks[i].group===group.value);}
function updateList(){
  const ids=visibleIndices(),pos=ids.indexOf(active);
  for(const button of quick.querySelectorAll("button")){
    const i=Number(button.dataset.trackIndex),selected=i===active;
    button.hidden=!ids.includes(i);button.style.display=button.hidden?"none":"";
    button.setAttribute("aria-pressed",String(selected));
    button.style.outline=selected?"2px solid currentColor":"";
  }
  count.textContent=ids.length+" / "+tracks.length+" 曲";
  prev.disabled=pos<=0;next.disabled=ids.length===0||pos===ids.length-1;
}
function updateMode(){if(active<0)return;const t=tracks[active];player.loop=!sequential.checked&&t.loop;now.textContent=t.title+(sequential.checked?"｜連続再生":t.loop?"｜ループ":"｜1回再生")+"｜"+privateReviewState(t);}
function step(delta){const ids=visibleIndices(),pos=ids.indexOf(active),i=ids[pos+delta];if(i!==undefined)choose(i,{restart:true});}
group.addEventListener("change",updateList);
sequential.addEventListener("change",updateMode);
prev.addEventListener("click",()=>step(-1));next.addEventListener("click",()=>step(1));
player.addEventListener("ended",()=>{if(sequential.checked&&visibleIndices().includes(active))step(1);});
async function choose(index,{restart=false}={}){
  const t=tracks[index];if(!t)return;const token=gen,position=!restart&&active>=0&&["主題","戦闘曲","演出デモ"].includes(t.group)&&tracks[active].group===t.group&&Math.abs(tracks[active].seconds-t.seconds)<=.05?player.currentTime:0;
  if(active!==index){player.pause();active=index;player.src=urls[index];if(position>0){player.addEventListener("loadedmetadata",()=>{if(token===gen&&active===index)player.currentTime=Math.min(position,player.duration);},{once:true});}}
  updateMode();updateList();miniSource=player;updateMini();try{await player.play();}catch(e){if(token===gen&&active===index)status.textContent="音声再生には再生ボタンの操作が必要です。";}
}
input.addEventListener("change",reset);get("music-pack-clear").addEventListener("click",()=>{reset();input.value="";});
load.addEventListener("click",async()=>{reset();const token=gen;load.disabled=true;status.textContent="端末内でSHA照合中";try{await importPack(input.files[0],token);}catch(e){if(token===gen)status.textContent="照合失敗："+e.message;}finally{if(token===gen)load.disabled=false;}});
get("music-play-a").addEventListener("click",()=>choose(Number(a.value)));get("music-play-b").addEventListener("click",()=>choose(Number(b.value)));
const others=[get("audio-a"),get("audio-b")].filter(Boolean);player.addEventListener("play",()=>{others.forEach(p=>p.pause());resetDirect();});others.forEach(p=>p.addEventListener("play",()=>{player.pause();resetDirect();miniSource=null;updateMini();}));directPlayer.addEventListener("play",()=>{player.pause();others.forEach(p=>p.pause());});save.addEventListener("click",()=>{const zip=verifiedZip,v=verifiedVersion;if(!zip||!v)return;cacheTask(async()=>{await cacheOp("readwrite",s=>s.put(zip,v.key));cacheStatus.textContent=v.label+"：端末に保存済み。次回は自動照合します。";});});
forget.addEventListener("click",()=>{const key=versionSelect.value;reset();input.value="";cacheTask(async()=>{await cacheOp("readwrite",s=>s.delete(key));cacheStatus.textContent="選択した版の端末保存を削除しました。別の版と元のZIPは保持されます。";});});
function restoreCache(preferLatest=false){cacheTask(async()=>{const token=gen;let v=versions.find(v=>v.key===versionSelect.value),zip=null;if(preferLatest){for(const candidate of [...versions].reverse()){zip=await cacheOp("readonly",s=>s.get(candidate.key));if(zip){v=candidate;break;}}}else{zip=await cacheOp("readonly",s=>s.get(v.key));}if(token!==gen)return;if(!zip){cacheStatus.textContent="端末保存なし";return;}versionSelect.value=v.key;cacheStatus.textContent="保存済みZIPを再照合中";try{require(zip.size===v.bytes&&await hash(await zip.arrayBuffer())===v.sha,"保存版不一致");await importPack(zip,token);if(token===gen)cacheStatus.textContent=v.label+"：端末に保存済み（再照合済み）";}catch(e){if(token===gen)cacheStatus.textContent="保存済みZIPの照合失敗。削除して正しいZIPを選択してください。";}});}
versionSelect.addEventListener("change",()=>{reset();input.value="";restoreCache();});
cacheControls();restoreCache(true);
window.addEventListener("pageshow",e=>{if(e.persisted)restoreCache(true);});
window.addEventListener("pagehide",()=>{resetDirect();reset();});
})();
