// Executes actual PrologueProgress.plan() with isolated dependencies.
// Run: node tests/prologue-save-route.test.cjs
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('js/prologue-progress.js','utf8');
const dom=new Map();
const context={
 document:{querySelector:(selector)=>{if(!dom.has(selector))dom.set(selector,{style:{display:''},classList:{add(){},remove(){}},hidden:false});return dom.get(selector);}},
 window:{MossForest:null,MossForestStory:null},
 MossForestStory:{canRestoreEarlyMap:()=>false,canRestoreFreeRoamMap:()=>false},
 MossForest:{map:null},
 flags:{},
 forestGobWins:0,
};
vm.createContext(context);
vm.runInContext(source,context);
const defeated=['moss_corruption_01','moss_corruption_02','moss_corruption_03'];
const progress=(stage,version=2)=>({version,storyStage:stage,defeated,subQuests:{}});
for(const [stage,expected] of [[13,'AFTERMATH'],[14,'FORT_FINALE'],[15,'PROLOGUE_END']]){
 for(const version of [1,2]){
  const actual=context.window.PrologueProgress.plan(progress(stage,version));
  assert.equal(actual.kind,expected,'old SAVE stage '+stage+' v'+version);
  assert.equal(actual.stage,stage);
  console.log('PASS SAVE v'+version+' stage '+stage+' → '+expected);
 }
}
const damaged=context.window.PrologueProgress.plan({...progress(14),defeated:[]});
assert.equal(damaged.stage,10,'inconsistent forest victories must not bypass progression');
console.log('PASS invalid stage14 with missing victories falls back to stage10');
console.log('7/7 SAVE routing cases passed');

// V01: characterization of the existing route contract, not a new SAVE schema.
const plan=context.window.PrologueProgress.plan;
function check(id,fn){fn();console.log('PASS '+id);}
check('SAVE-U01 unsupported version rejected',()=>{
 for(const version of [0,3,'2',undefined])assert.throws(()=>plan({...progress(13),version}),/Unsupported progress/);
});
check('SAVE-U02 duplicate defeat IDs cannot unlock progression',()=>{
 const data={...progress(14),defeated:[defeated[0],defeated[0],defeated[0]]};
 const route=plan(data);assert.equal(route.stage,10);assert.equal(route.kind,'FIELD_MAP');
});
check('SAVE-U03 training stage requires validated recovery',()=>{
 assert.throws(()=>plan(progress(2)),/Training save requires validated recovery/);
});
check('SAVE-U04 validated training recovery selects stage 1',()=>{
 const route=plan(progress(1),true);assert.equal(route.kind,'TRAINING_RETRY');assert.equal(route.stage,1);
});
check('SAVE-U05 invalid training route rejected',()=>{
 assert.throws(()=>plan(progress(1,1),true),/Invalid training plan/);
 assert.throws(()=>plan(progress(2,2),true),/Invalid training plan/);
});
check('SAVE-U06 planning leaves input unchanged',()=>{
 const data={...progress(14),defeated:[]};const before=JSON.stringify(data);
 Object.freeze(data.defeated);Object.freeze(data.subQuests);Object.freeze(data);
 assert.equal(plan(data).stage,10);assert.equal(JSON.stringify(data),before);
});
check('SAVE-U07 incomplete explicit event record rejected',()=>{
 assert.throws(()=>plan({...progress(13),legacyEvents:{v:1,drawer:false}}),/取得イベント/);
});
console.log('7/7 additional V01 contract cases passed');
