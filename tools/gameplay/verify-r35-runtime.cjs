'use strict';
// R35: pure verification of UTF-8 Git blob hashes, usable in an isolated JS harness or native Node.
function gitBlobSha(s){
 const bytes=[];
 for(const c of s){const n=c.codePointAt(0);if(n<128)bytes.push(n);else if(n<2048)bytes.push(192|n>>6,128|n&63);else if(n<65536)bytes.push(224|n>>12,128|n>>6&63,128|n&63);else bytes.push(240|n>>18,128|n>>12&63,128|n>>6&63,128|n&63)}
 const b=[...('blob '+bytes.length+'\0')].map(c=>c.charCodeAt(0)).concat(bytes),bits=b.length*8;b.push(128);while(b.length%64!==56)b.push(0);
 for(let k=7;k>=0;k--)b.push(Math.floor(bits/2**(8*k))&255);
 let h=[0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0];
 const rol=(x,n)=>(x<<n)|(x>>>(32-n));
 for(let p=0;p<b.length;p+=64){
  const w=[];for(let i=0;i<16;i++){const j=p+i*4;w[i]=(b[j]<<24)|(b[j+1]<<16)|(b[j+2]<<8)|b[j+3]}
  for(let i=16;i<80;i++)w[i]=rol(w[i-3]^w[i-8]^w[i-14]^w[i-16],1);
  let [a,c,d,e,f]=h;
  for(let i=0;i<80;i++){const k=i<20?0x5a827999:i<40?0x6ed9eba1:i<60?0x8f1bbcdc:0xca62c1d6,g=i<20?(c&d)|(~c&e):i<40?c^d^e:i<60?(c&d)|(c&e)|(d&e):c^d^e,t=(rol(a,5)+g+f+k+w[i])|0;f=e;e=d;d=rol(c,30);c=a;a=t}
  h=h.map((x,i)=>(x+[a,c,d,e,f][i])|0)
 }
 return h.map(x=>(x>>>0).toString(16).padStart(8,'0')).join('');
}
function verify(manifest,packs,modules=null,log=console.log){
 let n=0;const check=(v,msg)=>{if(!v)throw Error(msg);n++};
 check(gitBlobSha('')==='e69de29bb2d1d6434b8b29ae775ad8c2e48c5391','hash self-test');
 const files={};
 for(const [p,sha] of Object.entries(manifest.packs)){
  check(gitBlobSha(packs[p])===sha,'pack SHA '+p);const pack=JSON.parse(packs[p]);check(pack.source===manifest.detached,'pack source');
  for(const [path,v] of Object.entries(pack.files)){check(!Object.hasOwn(files,path)&&Object.hasOwn(manifest.overlay,path),'unexpected/duplicate path '+path);check(v.sha===manifest.overlay[path]&&gitBlobSha(v.content)===v.sha,'blob SHA '+path);files[path]=v.content;}
 }
 check(Object.keys(files).length===25&&Object.keys(manifest.overlay).every(p=>Object.hasOwn(files,p)),'complete overlay');
 const index=files['index.html'],inline=[...index.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)].filter(x=>x[1].trim());
 check(inline.length===10,'inline count');for(const x of inline){new Function(x[1]);n++}
 for(const [p,s] of Object.entries(files))if(/\.(js|cjs)$/.test(p)){new Function(s);n++}
 check(!/<script\s+[^>]*src=["'][^"']*candidate/.test(index),'unexpected candidate script activation');
 check(!/fieldCandidateHost\s*=\s*(?:window\.)?FieldRuntimeHostCandidate/.test(index),'unexpected runtime activation');
 check(manifest.excludedWorkflows.length===4&&Object.keys(files).every(p=>!p.startsWith('.github/')),'workflow exclusion');
 if(modules){for(const [p,sha] of Object.entries(manifest.modules)){check(gitBlobSha(modules[p])===sha,'candidate SHA '+p);new Function(modules[p]);n++}}
 log(JSON.stringify({assertions:n,overlay:Object.keys(files).length,modules:modules?Object.keys(manifest.modules).length:0,activation:'NONE'}));
 return {assertions:n,files};
}
if(require.main===module){
 const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process'),root=path.resolve(__dirname,'../..');
 const manifest=JSON.parse(fs.readFileSync(path.join(root,'docs/qa/gameplay-r35-runtime.json'),'utf8'));
 const packs=Object.fromEntries(Object.keys(manifest.packs).map(p=>[p,fs.readFileSync(path.join(root,p),'utf8')]));
 const modules=Object.fromEntries(Object.keys(manifest.modules).map(p=>[p,cp.execFileSync('git',['show',manifest.ownerBase+':'+p],{cwd:root,encoding:'utf8',maxBuffer:10*1024*1024})]));
 const {files}=verify(manifest,packs,modules);
 // Optional overlay export ONLY, to a new directory outside the repository; no checkout or overwrites.
 const args=process.argv.slice(2);
 if(args.length){
  if(args.length!==2||args[0]!=='--out')throw Error('usage: node tools/gameplay/verify-r35-runtime.cjs [--out /new/overlay-directory]');
  const out=path.resolve(args[1]),relative=path.relative(root,out);
  if(!relative||(!relative.startsWith('..'+path.sep)&&relative!=='..'&&!path.isAbsolute(relative)))throw Error('output must be outside repository');
  fs.mkdirSync(out,{recursive:false});
  for(const [p,s] of Object.entries(files)){const target=path.join(out,p);fs.mkdirSync(path.dirname(target),{recursive:true});fs.writeFileSync(target,s,{flag:'wx'});}
  console.log('Overlay only; apply to a separate disposable copy of ownerBase after review.');
 }
}
module.exports={verify,gitBlobSha};
