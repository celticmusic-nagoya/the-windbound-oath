'use strict';
// Native qualification runner; no dependency install, network, deployment or repository writes.
const {spawnSync}=require('node:child_process'),fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'../..');
const suites=[
  "tests/battle-action-input-candidate.test.cjs",
  "tests/battle-advanced-r12.test.cjs",
  "tests/battle-command-feedback-r13.test.cjs",
  "tests/battle-effect-candidate.test.cjs",
  "tests/battle-field-bridge-r14.test.cjs",
  "tests/battle-field-combined-r17.test.cjs",
  "tests/battle-field-lifecycle-r16.test.cjs",
  "tests/battle-field-settlement-r15.test.cjs",
  "tests/battle-field-stats-candidate.test.cjs",
  "tests/battle-integrated-timing-r11.test.cjs",
  "tests/battle-lab-preview-r18.test.cjs",
  "tests/battle-lab-r11.test.cjs",
  "tests/battle-rhythm-candidate.test.cjs",
  "tests/battle-skill-contract-candidate.test.cjs",
  "tests/battle-skill-cross-contract.test.cjs",
  "tests/battle-tactics-candidate.test.cjs",
  "tests/continue_restore.test.cjs",
  "tests/equipment-catalog-r10-cross.test.cjs",
  "tests/equipment-catalog-r10.test.cjs",
  "tests/gameplay-save-catalog-r20.test.cjs",
  "tests/gameplay-save-downgrade-r19.test.cjs",
  "tests/party-formation-candidate.test.cjs",
  "tests/prologue-return-save-guard.test.cjs",
  "tests/prologue-save-route.test.cjs",
  "tests/save_compatibility.test.cjs",
  "tests/shop-equipment-r09-ui.test.cjs",
  "tests/shop-equipment-r09.test.cjs"
];
const git=(...args)=>{const r=spawnSync('git',args,{cwd:root,encoding:'utf8',timeout:10000});if(r.status!==0)throw Error('git preflight: '+(r.stderr||r.error||r.status));return r.stdout.trim()};
const expected=process.argv[2];if(!/^[0-9a-f]{40}$/.test(expected||''))throw Error('Usage: node tools/gameplay/native-qa-r19.cjs <exact candidate SHA>');
if(git('rev-parse','HEAD')!==expected)throw Error('HEAD mismatch');
if(git('status','--porcelain','--untracked-files=all'))throw Error('Checkout must be clean');
git('cat-file','-e','6ae52ac473e0c0acb43f7a311b4ee36299a79072^{commit}');
if(suites.some(p=>!fs.existsSync(path.join(root,p))))throw Error('Suite missing');
const results=[];for(const p of suites){const started=Date.now(),r=spawnSync(process.execPath,[p],{cwd:root,encoding:'utf8',timeout:120000,maxBuffer:4*1024*1024,env:{...process.env,CONTINUE_TEST_FILTER:''}});const row={path:p,status:r.status===0&&!r.error?'PASS':'FAIL',exit:r.status,error:r.error?.message??null,ms:Date.now()-started,stdout:r.stdout??'',stderr:r.stderr??''};results.push(row);console.log(JSON.stringify(row))}
const pass=results.filter(x=>x.status==='PASS').length;console.log(JSON.stringify({head:expected,node:process.version,suites:results.length,pass,fail:results.length-pass,knownDowngradeLoss:true,browser:'NOT_RUN',android:'NOT_RUN',independent:'NOT_RUN'}));if(pass!==results.length)process.exitCode=1;
