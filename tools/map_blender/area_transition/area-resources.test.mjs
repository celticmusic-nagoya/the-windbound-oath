import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createAreaResources} from './area-resources.mjs';
const asset = (props={}) => ({disposes:0,dispose(){this.disposes++;},...props});
const root = (...objects) => ({traverse(fn){fn(this);for(const o of objects)fn(o);}});
const bitmap = () => ({bitmap:true,closes:0,close(){this.closes++;}});
const registry = () => createAreaResources({isBitmap:x=>x?.bitmap===true});
const mesh = (geometry, material, props={}) => ({geometry,material,...props});
test('shared material, texture, geometry and bitmap survive old area release',()=>{
 const r=registry(),b=bitmap(),t=asset({isTexture:true,source:{data:b}}),m=asset({map:t}),g=asset();
 const a=r.acquire(root(mesh(g,m),mesh(g,[m,m])),'village'),c=r.acquire(root(mesh(g,m)),'forest');
 assert.equal(r.resourceCount,4);assert.equal(r.refs(t),2);a.release();a.release();assert.equal(r.refs(t),1);assert.equal(t.disposes,0);assert.equal(b.closes,0);c.release();assert.equal(r.resourceCount,0);assert.deepEqual([g.disposes,m.disposes,t.disposes,b.closes],[1,1,1,1]);
});
test('two different textures with shared bitmap close it only after both release',()=>{
 const r=registry(),b=bitmap(),t1=asset({isTexture:true,source:{data:b}}),t2=asset({isTexture:true,source:{data:b}});
 const a=r.acquire(root(mesh(asset(),asset({map:t1}))),'a'),c=r.acquire(root(mesh(asset(),asset({map:t2}))),'b');a.release();assert.equal(t1.disposes,1);assert.equal(t2.disposes,0);assert.equal(b.closes,0);c.release();assert.equal(b.closes,1);
});
test('retired resource cannot be acquired; failed discovery leaves counts unchanged',()=>{
 const r=registry(),g=asset(),m=asset(),a=r.acquire(root(mesh(g,m)),'a');a.release();assert.throws(()=>r.acquire(root(mesh(asset(),m)),'b'),/retired/);assert.equal(r.resourceCount,0);
});
test('same root cannot be leased twice or resurrected',()=>{
 const r=registry(),x=root(mesh(asset(),asset())),a=r.acquire(x,'a');assert.throws(()=>r.acquire(x,'b'),/fresh/);a.release();assert.throws(()=>r.acquire(x,'b'),/fresh/);
});
test('unsupported skeleton/morph/shader fail before ownership',()=>{
 const r=registry();for(const o of [mesh(asset(),asset(),{skeleton:{}}),mesh(asset(),asset(),{morphTexture:{}}),mesh(asset(),asset({uniforms:{}}))])assert.throws(()=>r.acquire(root(mesh(asset(),asset()),o),'a'),/unsupported|qualified/);assert.equal(r.resourceCount,0);
});
test('instanced mesh disposal preserves shared geometry and material',()=>{
 const r=registry(),g=asset(),m=asset(),a=asset({isInstancedMesh:true,geometry:g,material:m}),b=asset({isInstancedMesh:true,geometry:g,material:m});
 const x=r.acquire(root(a),'a'),y=r.acquire(root(b),'b');x.release();assert.equal(a.disposes,1);assert.equal(b.disposes,0);assert.equal(g.disposes,0);y.release();assert.deepEqual([b.disposes,g.disposes,m.disposes],[1,1,1]);
});
test('bitmap closes after texture disposal, including array source',()=>{
 const log=[],r=registry(),b={bitmap:true,close(){log.push('bitmap')}},t=asset({isTexture:true,source:{data:[b,b]},dispose(){log.push('texture')}});r.acquire(root(mesh(asset(),asset({map:t,normalMap:t}))),'a').release();assert.deepEqual(log,['texture','bitmap']);
});
test('dispose failures reported without skipping remaining resources',()=>{
 const r=registry(),g=asset({dispose(){throw Error('GPU error')}}),m=asset(),a=r.acquire(root(mesh(g,m)),'a');assert.throws(()=>a.release(),AggregateError);assert.equal(m.disposes,1);assert.equal(r.resourceCount,0);a.release();assert.equal(m.disposes,1);
});

import vm from 'node:vm';
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {createAreaTransition} from './area-transition.mjs';
const coordinatorSource=fs.readFileSync(process.env.AREA_COORDINATOR_SOURCE||new URL('../../../js/load-coordinator.js',import.meta.url));
assert.equal(createHash('sha1').update(`blob ${coordinatorSource.length}\0`).update(coordinatorSource).digest('hex'),'68d9ee32857cb0ad5c7fb4059a3addb904b16aa9');
async function integrated(){
 const window={LoadingInput:{lock(){},release(){}},LoadingView:{open(){},close(){},async settle(){}}};
 vm.runInNewContext(coordinatorSource.toString(),{window,document:{getElementById:()=>null,addEventListener(){}},addEventListener(){}});
 const coordinator=window.LoadCoordinator;await coordinator.boot(async()=>{});
 const r=registry(),sharedBitmap=bitmap(),shared=asset({isTexture:true,source:{data:sharedBitmap}}),owned=[];
 const target=areaId=>({areaId,spawnId:'entry'});
 function lease(t){const local=asset({isTexture:true});owned.push(local);return r.acquire(root(mesh(asset(),asset({map:shared,normalMap:local}))),t);}
 let visible=lease(target('village')),load=async t=>lease(t);
 const adapter=createAreaTransition({coordinator,initial:{target:target('village'),lease:visible},load:(...args)=>load(...args),validate:(l,t)=>t.areaId!=='invalid',stage(next,prior){assert.equal(visible,prior);visible=next;return()=>{visible=prior;};}});
 return {coordinator,r,shared,sharedBitmap,owned,target,lease,adapter,visible:()=>visible,setLoad:fn=>load=fn};
}
test('integrated coordinator and registry: 60 transitions plus rejected destination',async()=>{
 const f=await integrated();for(let i=0;i<20;i++)for(const id of ['cliff','forest','village']){
  assert.equal((await f.adapter.enter(f.target(id))).status,'committed');assert.equal(f.r.refs(f.shared),1);assert.equal(f.shared.disposes,0);assert.equal(f.sharedBitmap.closes,0);assert.equal(f.r.resourceCount,5);assert.equal(f.owned.at(-1).disposes,0);assert.ok(f.owned.slice(0,-1).every(x=>x.disposes===1));
 }
 assert.equal((await f.adapter.enter(f.target('invalid'))).status,'failed');assert.equal(f.visible().target.areaId,'village');assert.equal(f.owned.at(-1).disposes,1);assert.equal(f.r.refs(f.shared),1);f.visible().release();assert.equal(f.r.resourceCount,0);assert.equal(f.shared.disposes,1);assert.equal(f.sharedBitmap.closes,1);assert.equal(f.owned.length,62);assert.ok(f.owned.every(x=>x.disposes===1));
});
test('late candidate sharing active texture releases only its own lease',async()=>{
 const f=await integrated();let resolve,signal;f.setLoad((t,o)=>{signal=o.signal;return new Promise(r=>resolve=r);});const p=f.adapter.enter(f.target('forest'));f.coordinator.supersede();assert.equal(signal.aborted,true);f.setLoad(async t=>f.lease(t));assert.equal((await f.adapter.enter(f.target('cliff'))).status,'committed');const late=f.lease(f.target('forest'));assert.equal(f.r.refs(f.shared),2);resolve(late);assert.equal((await p).status,'cancelled');assert.equal(f.r.refs(f.shared),1);assert.equal(f.visible().target.areaId,'cliff');assert.equal(f.shared.disposes,0);assert.equal(f.owned.at(-1).disposes,1);f.visible().release();assert.equal(f.r.resourceCount,0);
});
