'use strict';
// R26: reproduce and verify the exact detached review candidate; no game checkout mutation.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const assert=require('node:assert/strict'),{execFileSync}=require('node:child_process');
const BASE='1a1992c84bae8cd28656cf0e12f5041626738896';
const OUT='a631efac912916d55f5e2d7613a124639b79f037';
const DETACHED='4714ed2e83036ad53f241329a9079f3464635891';
const BLOBS={
 'index.html':'b0de55555cf7dc6a8d548eb27dd0ac97e8a6234e',
 'js/load-coordinator.js':'68d9ee32857cb0ad5c7fb4059a3addb904b16aa9',
 'tools/gameplay/field-victory-r15-patch.cjs':'fdf1e07fa1e89f4f032327c86a27aacae03d0ba6',
 'tools/gameplay/field-load-generation-r16-patch.cjs':'0d883548568ca59176828a9552f3fc961ff7b7af',
 'tools/gameplay/field-result-owner-r17-patch.cjs':'9b24941bda3a143d047dab26683be8c7c8588232',
 'tests/battle-field-combined-r17.test.cjs':'88e7cdf3122ad4a5f26411c44dba68747660fadf',
 'js/battle-field-lifecycle-candidate.js':'6513e746b2318e2e6742aa6fdf8d108a4aaad86b',
 'js/battle-field-settlement-candidate.js':'666a2b4e8048e253fbc258a9245887f945b23d9f',
 'js/battle-field-bridge-candidate.js':'3e011c385f1bbf714c91e0535f78271e46c409e8',
 'js/battle-field-stats-candidate.js':'41c880ff7080fd69841a8110c52156966e7cf51d',
 'js/battle-lab-candidate.js':'667613ce2b886436518dd04b60af4bbf7974836c',
 'js/party-formation-candidate.js':'bed770acb2c076c78ebaab717cd443804fcbfc34',
 'js/battle-effect-candidate.js':'c3aa31ebdfa54be7637321b79bde2741bd2f4464',
 'js/battle-skill-contract-candidate.js':'a32bf6e2cff0a566d89b0d4619ce7e69a1a3b35f',
 'js/battle-tactics-candidate.js':'36a85c6bb3137e1b991e650fd2d89c33d2e649ad',
 'js/battle-rhythm-candidate.js':'abbc894426c0e863c88a768b8101c44c985118d5',
 'js/battle-action-input-candidate.js':'1c3dd955f252f9a303589999b1fae151bf54cdc1'
};
const PATCHES=Object.keys(BLOBS).filter(p=>p.startsWith('tools/'));
const TEST='tests/battle-field-combined-r17.test.cjs';
function replay(files){
 let html=files['index.html'];
 for(const p of PATCHES){
  const m={exports:{}};new Function('module',files[p])(m);html=m.exports(html);
 }
 return html;
}
function run(){
 const root=execFileSync('git',['rev-parse','--show-toplevel'],{encoding:'utf8'}).trim();
 const git=(args,opts={})=>execFileSync('git',args,{cwd:root,maxBuffer:16*1024*1024,...opts});
 const hash=data=>git(['hash-object','--stdin'],{input:data,encoding:'utf8'}).trim();
 const files={};
 for(const [p,sha] of Object.entries(BLOBS)){
  const bytes=git(['show',BASE+':'+p]);assert.equal(hash(bytes),sha,p);
  files[p]=bytes.toString('utf8');
 }
 const html=replay(files);assert.equal(hash(html),OUT,'R26 replay output mismatch');
 const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'two-r26-'));
 try{
  for(const [p,s] of Object.entries(files)){
   const f=path.join(tmp,p);fs.mkdirSync(path.dirname(f),{recursive:true});fs.writeFileSync(f,s);
  }
  const check=()=>{
   const result=execFileSync(process.execPath,[TEST],{cwd:tmp,encoding:'utf8'});
   assert.match(result,/GAMEPLAY-R17 combined assertions PASS: 81\b/);console.log(result.trim());
  };
  check();
  fs.writeFileSync(path.join(tmp,'index.html'),html);
  // The three transforms are already applied. Keep all original assertions unchanged.
  for(const p of PATCHES)fs.writeFileSync(path.join(tmp,p),'module.exports=s=>s;\n');
  check();
  console.log(JSON.stringify({baseline:BASE,detached:DETACHED,output:OUT,verifiedBlobs:Object.keys(BLOBS).length,node:process.version}));
 }catch(e){console.error('Failure fixture preserved at '+tmp);throw e;}
 fs.rmSync(tmp,{recursive:true,force:true});
}
if(require.main===module)run();
module.exports={replay,BASE,OUT,DETACHED,BLOBS,PATCHES};
