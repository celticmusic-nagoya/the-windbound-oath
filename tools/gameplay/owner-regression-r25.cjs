'use strict';
// Run from an authorized repository checkout. Never writes to the source checkout or user saves.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {execFileSync,spawnSync} = require('node:child_process');
const assert = require('node:assert/strict');
const BASE='1a1992c84bae8cd28656cf0e12f5041626738896';
const TREE='4acf684e299ebfd910c821f72733aa7c1959bf2a';
const MAIN='6ae52ac473e0c0acb43f7a311b4ee36299a79072';
const OLD='df15a5a0876eb339fee72b0c30760d6f16715ab9';
const BLOBS={
 'index.html':'b0de55555cf7dc6a8d548eb27dd0ac97e8a6234e',
 'css/save-slots.css':'73fc7b10946596aa5d8f42bb4f1f03756b03fd90',
 'js/save-slots.js':'2a2068df083501db94411e4b20244d00833c9814',
 'js/battle-checkpoint.js':'39817a18018db701396618deb6fb48363acc13c1',
 'js/hidden-checkpoints.js':'3b2c69d54293af761ec22c7a5bfe65707c2af416',
 'js/save-catalog-guard-candidate.js':'9be7a7e0835adb456358a4efe49e20156367efae',
 'js/data/equipment-data.js':'96a152192e48f1908645d66caae528acdfa0914f',
 'js/gameover-policy.js':'70b605bc17d02acc32e649d07742c1f41fc50f7c',
 'js/title-screen.js':'b2c222b2fbfa0b2dfe11f3ad5cd49728008adc0d',
 'js/save-continue.js':'32f85386199900ea4f2887d344b3cd47fbfc4c8f',
 'js/prologue-combat.js':'341f4d1a57660084216c563f78db01cebe4045e3',
 'js/battle-loading.js':'b2c80547bba347c7cfc3d2ba25297da511328b4e',
 'js/gameover-screen.js':'b075837785699af77196bf83ce77b485234c3058',
 'js/field/moss-forest-runtime.js':'9e2775c63766ae2928def223800361296d08dac3',
 'js/field/field-monsters.js':'2261baae1793038c1110ddd07178cbeaca1f9f4c',
 'js/field/field-navigation.js':'929f30809fb7bff536f3bfe196b3e7b88b8c1bff',
 'tests/save-slots.test.js':'8fb45dcd78156ce3715ee0f2db7d725a0066b192',
 'tests/battle-checkpoint.test.cjs':'c0107feb7538b9efe85815d51451ce9b4d4ea110',
 'tests/hidden-checkpoints.test.cjs':'0a72fd12b93c7e1701dc35d4d65e2e36c4c5a8be',
 'tests/gameover-policy.test.js':'e06536e4158265b36ac1039db1f1511bb55e3440',
 'tests/save-slots-integration.test.cjs':'a5792b53d1c47555b08287385a6d530d834ca7cc',
 'tests/gameover-no-rewind.test.cjs':'5ae2458d35d5296b28c5f5372464a551d3138b58',
 'tests/gameover-title-return.test.js':'5b5212d590962278d7190879c23269865001b574',
 'tests/prologue-return-save-guard.test.cjs':'83bcff7196bf7cad65d09dec1d774f004dc8891b'
};
const fixtures=['tests/save-slots.test.js','tests/battle-checkpoint.test.cjs','tests/hidden-checkpoints.test.cjs'];
function adaptFixture(source){
 const anchor='vm.runInNewContext(source,{window';
 assert.equal(source.split(anchor).length,2,'fixture anchor must occur once');
 const injection="vm.runInNewContext(fs.readFileSync('js/save-catalog-guard-candidate.js','utf8')+'\\n'+fs.readFileSync('js/data/equipment-data.js','utf8')+'\\n'+source,{window";
 return source.replace(anchor,injection);
}
const titleExtra=`
test('actual navigation failure returns false',()=>{
 const location={href:'https://example.test/game/index.html',search:'',assign(){throw Error('navigation blocked')}};
 const window={location};
 vm.runInNewContext(script,{window,location,URL,URLSearchParams});
 assert.equal(window.TitleScreen.returnToTitle(),false);
});
test('openLoad intent is stored separately and cleared on ordinary title return',()=>{
 const values=new Map();
 const sessionStorage={setItem:(k,v)=>values.set(k,v),removeItem:k=>values.delete(k)};
 const location={href:'https://example.test/game/index.html',search:'',assign(){}};
 const window={location};
 vm.runInNewContext(script,{window,location,URL,URLSearchParams,sessionStorage});
 assert.equal(window.TitleScreen.returnToTitle({openLoad:true}),true);
 assert.equal(values.get('two_gameover_open_load'),'1');
 assert.equal(window.TitleScreen.returnToTitle(),true);
 assert.equal(values.has('two_gameover_open_load'),false);
});
`;
function run(){
 const root=execFileSync('git',['rev-parse','--show-toplevel'],{encoding:'utf8'}).trim();
 const git=(args,opts={})=>execFileSync('git',args,{cwd:root,maxBuffer:16*1024*1024,...opts});
 assert.equal(git(['rev-parse',BASE+'^{tree}'],{encoding:'utf8'}).trim(),TREE,'detached baseline tree mismatch; rebuild using R24 manifest');
 function read(ref,file,expected){
  const data=git(['show',ref+':'+file]);
  assert.equal(git(['hash-object','--stdin'],{input:data,encoding:'utf8'}).trim(),expected,'blob mismatch: '+file);
  return data;
 }
 const raw=Object.fromEntries(Object.entries(BLOBS).map(([file,sha])=>[file,read(BASE,file,sha)]));
 const old=read(MAIN,'js/data/equipment-data.js',OLD);
 let failed=false;
 for(const mode of ['candidate','old']){
  const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'two-r25-'+mode+'-'));
  for(const [file,data] of Object.entries(raw)){
   const target=path.join(tmp,file);fs.mkdirSync(path.dirname(target),{recursive:true});
   const bytes=file==='js/data/equipment-data.js'&&mode==='old'?old:fixtures.includes(file)?adaptFixture(data.toString('utf8')):file==='tests/gameover-title-return.test.js'?data.toString('utf8')+titleExtra:data;
   fs.writeFileSync(target,bytes);
  }
  const tests=Object.keys(BLOBS).filter(f=>f.startsWith('tests/'));
  console.log(JSON.stringify({baseline:BASE,tree:TREE,mode,blobsVerified:Object.keys(BLOBS).length+1,node:process.version,tmp}));
  const result=spawnSync(process.execPath,['--test',...tests],{cwd:tmp,stdio:'inherit'});
  if(result.error||result.status!==0){failed=true;console.error('FAIL; temporary fixture retained: '+tmp,result.error||result.status);}
  else {fs.rmSync(tmp,{recursive:true,force:true});console.log('PASS '+mode);}
 }
 process.exitCode=failed?1:0;
}
if(require.main===module)run();
module.exports={adaptFixture,titleExtra,BLOBS,BASE,TREE,MAIN,OLD};
