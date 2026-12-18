'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),cp=require('node:child_process');
const path=process.argv[2]||'js/load-coordinator.js',sha='68d9ee32857cb0ad5c7fb4059a3addb904b16aa9';
const source=fs.readFileSync(path);assert.equal(cp.execFileSync('git',['hash-object','--stdin'],{input:source,encoding:'utf8'}).trim(),sha);
let count=0;const eq=(a,b)=>{assert.deepEqual(a,b);count++};
function fixture(){
 const listeners={},nodes={},locks=new Set(),views=new Set();let failSettle=false,cancelMap=0,cancelBattle=0;
 const window={LoadingInput:{lock:k=>locks.add(k),release:k=>locks.delete(k),allowedTarget:()=>false},LoadingView:{open:k=>views.add(k),close:k=>views.delete(k),async settle(){if(failSettle)throw Error('settle')}},MossForest:{cancelPendingEnter(){cancelMap++}},BattleLoading:{cancel(){cancelBattle++}}};
 const document={getElementById:id=>nodes[id]??= {addEventListener(k,fn){listeners[id+':'+k]=fn}},addEventListener(k,fn){listeners[k]=fn}};
 vm.runInNewContext(source.toString('utf8'),{window,document,addEventListener:(k,fn)=>listeners[k]=fn});
 return {lc:window.LoadCoordinator,listeners,nodes,locks,views,fail:v=>failSettle=v,counts:()=>[cancelMap,cancelBattle]};
}
(async()=>{
 let x=fixture(),c=x.lc;eq(c.phase,'BOOTING');eq(c.canSave,false);eq(await c.run(()=>{throw Error('must not run')}),false);
 eq(await c.boot(async t=>{eq(c.current(t),true);eq(c.canSave,false)}),true);eq(c.phase,'READY');eq(c.canSave,true);eq(x.locks.size,0);eq(x.views.size,0);
 let invalidations=0;const unwatch=c.onInvalidate(()=>invalidations++);let tries=0;
 const run=()=>c.run(async t=>{eq(c.current(t),true);if(++tries===1)throw Error('fault')},run);
 eq(await run(),false);eq(c.phase,'FAILED');eq(c.canSave,false);eq(x.locks.size,1);eq(x.nodes.retryLoad.hidden,false);
 eq(await c.retry(),true);eq(c.phase,'READY');eq(x.locks.size,0);eq(invalidations,2);unwatch();
 x.fail(true);eq(await c.run(async()=>{},()=>Promise.resolve(false)),false);eq(c.phase,'FAILED');eq(c.canSave,false);x.fail(false);
 let unblock;const wait=new Promise(r=>unblock=r);const pending=c.run(async()=>wait);eq(c.phase,'LOADING');const old=c.generation;c.supersede();eq(c.current(old),false);unblock();eq(await pending,false);eq(c.phase,'READY');eq(c.canSave,true);eq(x.locks.size,0);eq(x.views.size,0);
 const e={target:{closest:()=>null},preventDefault(){this.prevented=true},stopImmediatePropagation(){this.stopped=true}};x.fail(true);await c.run(async()=>{});x.listeners.keydown(e);eq(e.prevented,true);eq(e.stopped,true);
 const g=c.generation;x.listeners.pagehide({persisted:true});eq(c.generation,g);eq(c.phase,'FAILED');x.listeners.pagehide({persisted:false});eq(c.generation,g+1);eq(c.phase,'BOOTING');eq(c.canSave,false);eq(x.counts(),[2,1]);eq(x.locks.size,0);
 console.log(JSON.stringify({node:process.version,sourceSha:sha,assertions:count,status:'PASS'}));
})().catch(e=>{console.error(e);process.exitCode=1});
