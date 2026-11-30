import {chromium} from 'playwright';
import {spawn} from 'node:child_process';
import {mkdir} from 'node:fs/promises';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const host='http://127.0.0.1:8767';
const server=spawn('python3',['-m','http.server','8767','--bind','127.0.0.1'],{stdio:'ignore'});
let browser;
function fixture(amplitude){
 const frames=48000, data=Buffer.alloc(44+frames*2);
 data.write('RIFF');data.writeUInt32LE(data.length-8,4);data.write('WAVEfmt ',8);
 data.writeUInt32LE(16,16);data.writeUInt16LE(1,20);data.writeUInt16LE(1,22);
 data.writeUInt32LE(48000,24);data.writeUInt32LE(96000,28);data.writeUInt16LE(2,32);data.writeUInt16LE(16,34);
 data.write('data',36);data.writeUInt32LE(frames*2,40);
 let energy=0,peak=0;for(let i=0;i<frames;i++){const x=Math.round(amplitude*Math.sin(2*Math.PI*220*i/48000));data.writeInt16LE(x,44+i*2);energy+=x*x;peak=Math.max(peak,Math.abs(x));}
 const db=x=>20*Math.log10(x/32768);
 return {data,sha:createHash('sha256').update(data).digest('hex'),m:{channels:1,sample_rate:48000,frames,sample_peak_dbfs:db(peak),rms_dbfs:db(Math.sqrt(energy/frames)),full_scale_samples:0}};
}
try{
 for(let i=0;i<40;i++){try{if((await fetch(host)).ok)break;}catch{}await new Promise(r=>setTimeout(r,250));}
 browser=await chromium.launch({args:['--autoplay-policy=no-user-gesture-required']});
 const page=await browser.newPage({viewport:{width:390,height:844},reducedMotion:'reduce'});
 const errors=[],writes=[];page.on('pageerror',e=>errors.push(e.message));page.on('request',req=>{if(!['GET','HEAD'].includes(req.method()))writes.push(req.url());});
 await page.route('https://**/*',route=>route.fulfill({status:503,body:'fixture offline'}));
 await page.addInitScript(()=>{
  const original=AudioContext.prototype.createGain;
  window.__audioTestGains=[];
  AudioContext.prototype.createGain=function(){const node=original.call(this);window.__audioTestGains.push(node);return node;};
 });
 await page.goto(host+'/index.html');
 const a=fixture(16000),b=fixture(8000);
 const receipt={schema:'two.audio.candidate.v1',candidate_only:true,preset:'warm',backend:'synthetic fixture',source_sha256:a.sha,output_sha256:b.sha,before:a.m,after:b.m};
 const put=(id,name,buffer,mimeType)=>page.locator('#'+id).setInputFiles({name,mimeType,buffer});
 const loud=(r)=>put('audio-loudness','loudness.json',Buffer.from(JSON.stringify(r)),'application/json');
 const rec=r=>put('audio-receipt','receipt.json',Buffer.from(JSON.stringify(r)),'application/json');
 await put('audio-source','source.wav',a.data,'audio/wav');await put('audio-candidate','candidate.wav',b.data,'audio/wav');await rec(receipt);
 await page.locator('#audio-check').click();await page.waitForFunction(()=>document.querySelector('#audio-status').textContent.includes('照合 PASS'));
 await page.waitForFunction(()=>['audio-a','audio-b'].every(id=>document.getElementById(id).readyState>=1));
 assert.match(await page.locator('#audio-b-metrics').innerText(),/1\.000 秒/);
 await page.locator('#audio-a').evaluate(p=>{p.currentTime=.2;return p.play()});
 await page.locator('#audio-switch').click();await page.waitForFunction(()=>document.getElementById('audio-a').paused&&!document.getElementById('audio-b').paused);
 assert.ok(await page.locator('#audio-b').evaluate(p=>p.currentTime>=.15));
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await mkdir('qa-output',{recursive:true});await page.locator('#audio-review').screenshot({path:'qa-output/audio-comparison-mobile.png'});
 const rh=createHash('sha256').update(JSON.stringify(receipt)).digest('hex');
 const lm={schema:'two.audio.loudness-inspection.v1',candidate_only:true,source_receipt_sha256:rh,before:{sha256:a.sha,pcm:a.m,integrated_lufs:-10,true_peak_dbtp:-6,loudness_range_lu:0},after:{sha256:b.sha,pcm:b.m,integrated_lufs:-16,true_peak_dbtp:-12,loudness_range_lu:0},delta_lufs:-6,qa:{sha_pcm:'PASS',lufs:'MEASURED',true_peak:'MEASURED'}};
 await loud({schema:'two.audio.packet-inspection.v1',candidate_only:true,pairs:{warm:lm,repeat:lm}});
 await page.locator('#audio-check').click();await page.waitForFunction(()=>document.querySelector('#audio-loudness-status').textContent.includes('紐付け一致'));
 assert.match(await page.locator('#audio-loudness-a').innerText(),/-10.00 LUFS/);
 await page.locator('#audio-match-level').check();await page.waitForFunction(()=>document.querySelector('#audio-gain-status').textContent.includes('A -6.00 dB / B 0.00 dB'));
 const applied=await page.evaluate(()=>window.__audioTestGains.map(n=>n.gain.value));
 assert.equal(applied.length,2);assert.ok(Math.abs(applied[0]-Math.pow(10,-6/20))<1e-6);assert.equal(applied[1],1);
 await page.locator('#audio-match-level').uncheck();assert.deepEqual(await page.evaluate(()=>window.__audioTestGains.map(n=>n.gain.value)),[1,1]);assert.match(await page.locator('#audio-gain-status').innerText(),/補正なし/);
 await page.locator('#audio-match-level').check();await page.waitForFunction(()=>document.querySelector('#audio-gain-status').textContent.includes('A -6.00 dB'));
 await loud({...lm,source_receipt_sha256:'0'.repeat(64)});await page.locator('#audio-check').click();await page.waitForFunction(()=>document.querySelector('#audio-loudness-status').textContent.includes('拒否'));assert.equal(await page.locator('#audio-loudness-results').isVisible(),false);assert.deepEqual(await page.evaluate(()=>window.__audioTestGains.map(n=>n.gain.value)),[1,1]);
 await loud({schema:'two.audio.packet-inspection.v1',candidate_only:true,pairs:{warm:lm,conflict:{...lm,after:{...lm.after,integrated_lufs:-17},delta_lufs:-7}}});await page.locator('#audio-check').click();await page.waitForFunction(()=>document.querySelector('#audio-loudness-status').textContent.includes('競合'));
 await page.locator('#audio-loudness').setInputFiles([]);
 await rec({...receipt,output_sha256:'0'.repeat(64)});await page.locator('#audio-check').click();await page.waitForFunction(()=>document.querySelector('#audio-status').textContent.includes('SHA-256不一致'));assert.equal(await page.locator('#audio-results').isVisible(),false);
 await rec({...receipt,after:{...b.m,rms_dbfs:0}});await page.locator('#audio-check').click();await page.waitForFunction(()=>document.querySelector('#audio-status').textContent.includes('測定記録不一致'));assert.equal(await page.locator('#audio-results').isVisible(),false);
 await rec(receipt);await page.locator('#audio-check').click();await page.waitForFunction(()=>document.querySelector('#audio-status').textContent.includes('照合 PASS'));await page.locator('#audio-clear').click();
 assert.equal(await page.locator('#audio-results').isVisible(),false);assert.equal(await page.locator('#audio-source').evaluate(x=>x.files.length),0);assert.equal(await page.locator('#audio-a').getAttribute('src'),null);
 await page.locator('#audio-mode').selectOption('music');
 assert.equal(await page.locator('#audio-wav-inputs').isVisible(),false);
 await page.locator('#audio-check').click();await page.waitForFunction(()=>document.querySelector('#audio-status').textContent.includes('ファイルサイズ不一致'));
 assert.equal(await page.locator('#audio-results').isVisible(),false);
 const fake=Buffer.alloc(408435);fake.write('OggS');
 await put('audio-music-a','fake.ogg',fake,'audio/ogg');await put('audio-music-b','fake.ogg',Buffer.alloc(356433),'audio/ogg');
 await page.locator('#audio-check').click();await page.waitForFunction(()=>document.querySelector('#audio-status').textContent.includes('SHA-256不一致'));
 assert.equal(await page.locator('#audio-results').isVisible(),false);
 if(process.env.TWO_MUSIC_TEST_DIR){
   const dir=process.env.TWO_MUSIC_TEST_DIR;
   await page.locator('#audio-music-a').setInputFiles(join(dir,'a01.zip'));await page.locator('#audio-music-b').setInputFiles(join(dir,'a02.zip'));
   await page.locator('#audio-check').click();await page.waitForFunction(()=>document.querySelector('#audio-status').textContent.includes('照合 PASS'));
   await page.waitForFunction(()=>['audio-a','audio-b'].every(id=>document.getElementById(id).readyState>=1));
   const media=await page.evaluate(()=>['audio-a','audio-b'].map(id=>({duration:document.getElementById(id).duration,loop:document.getElementById(id).loop})));
   assert.ok(media.every(x=>x.loop&&Math.abs(x.duration-24)<=.02),'native media duration within 20ms; exact decoded frame count verified separately');
   assert.match(await page.locator('#audio-loudness-a').innerText(),/-17.02 LUFS/);assert.match(await page.locator('#audio-loudness-b').innerText(),/-17.20 LUFS/);
   await page.locator('#audio-match-level').check();await page.waitForFunction(()=>document.querySelector('#audio-gain-status').textContent.includes('A -0.18 dB / B 0.00 dB'));
   const g=await page.evaluate(()=>window.__audioTestGains.map(n=>n.gain.value));assert.ok(Math.abs(g[0]-Math.pow(10,-.18/20))<1e-6);assert.equal(g[1],1);
   await page.locator('#audio-a').evaluate(p=>{p.currentTime=9;return p.play()});await page.locator('#audio-switch').click();await page.waitForFunction(()=>document.getElementById('audio-a').paused&&!document.getElementById('audio-b').paused);
   assert.ok(await page.locator('#audio-b').evaluate(p=>p.currentTime>=8.9));
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await page.locator('#audio-review').screenshot({path:'qa-output/rilde-music-ab-mobile.png'});
   // Raw extracted Ogg inputs must also work; swap is refused by per-slot pins.
   await page.locator('#audio-music-a').setInputFiles(join(dir,'a01.ogg'));await page.locator('#audio-music-b').setInputFiles(join(dir,'a02.ogg'));
   await page.locator('#audio-check').click();await page.waitForFunction(()=>document.querySelector('#audio-status').textContent.includes('照合 PASS'));
   await page.locator('#audio-music-a').setInputFiles(join(dir,'a02.ogg'));await page.locator('#audio-check').click();await page.waitForFunction(()=>document.querySelector('#audio-status').textContent.includes('ファイルサイズ不一致'));
   assert.equal(await page.locator('#audio-results').isVisible(),false);
   console.log('PASS: exact existing A01/A02 ZIP and Ogg bytes, 24s playback, level attenuation, switch, mobile, wrong slot rejection');
 }
 await page.locator('#audio-mode').selectOption('wav');assert.equal(await page.locator('#audio-wav-inputs').isVisible(),true);assert.equal(await page.locator('#audio-music-a').evaluate(x=>x.files.length),0);
 assert.equal(await page.locator('#music-library').count(),1);
 assert.equal(await page.locator('#music-pack-results').isVisible(),false);
 await page.locator('#music-pack-load').click();
 await page.waitForFunction(()=>document.querySelector('#music-pack-status').textContent.includes('サイズ不一致'));
 await put('music-pack','invalid.zip',Buffer.alloc(8341098),'application/zip');
 await page.locator('#music-pack-load').click();
 await page.waitForFunction(()=>document.querySelector('#music-pack-status').textContent.includes('SHA-256不一致'));
 assert.equal(await page.locator('#music-pack-results').isVisible(),false);
 await page.locator('#music-pack-clear').click();
 assert.equal(await page.locator('#music-pack').evaluate(x=>x.files.length),0);
 assert.equal(await page.locator('#music-player').getAttribute('src'),null);
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 console.log('PASS: music library UI, real Web Crypto wrong ZIP rejection, clear, mobile; protected music not used in public CI');
 assert.deepEqual(writes,[]);assert.deepEqual(errors,[]);
 console.log('PASS: PCM and exact hashes, native playback, same-position A/B, mismatch rejection, clear, mobile, no network writes');
}finally{await browser?.close();server.kill();}
