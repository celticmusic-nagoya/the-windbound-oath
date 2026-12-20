'use strict';
const PIN={ref:'64b81861e7d07a570f29963bbb24d7791c91d0d3',path:'js/field/moss-forest-runtime.js',sha:'9e2775c63766ae2928def223800361296d08dac3'};
async function verify(source,log=console.log){
 const start=source.indexOf("const ENTRY_FIELDS="),end=source.indexOf("function transitionTo(",start);
 if(start<0||end<start)throw Error('source anchors');
 const actual=source.slice(start,end);
 let count=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b,count}));count++};
 function fixture({fault=null,wall=false,old=true,hold=false}={}){
 return new Function('opts',[
 "const map=id=>({id,world:{width:320,height:320},spawns:{default:'start',points:{start:{x:49,y:74}}}});const oldMap=map('old'),newMap=map('new');",
 "let fault=opts.fault,enterGeneration=0,enterCount=0,entry=null,recoveryRequired=false,externalLock=false,entryErrorPanel=null,generation=7,unmounts=0,mounts=0,resolveHold;const waiting=new Promise(r=>resolveHold=r);",
 "const S={configured:true,map:opts.old?oldMap:null,mapId:opts.old?'old':null,forest:opts.old?{blocked:()=>false}:null,active:opts.old,busy:false,x:64,y:64,fx:16,fy:82,fl:0,fionaHold:false,transitionLatch:false,battleLatch:false,trail:[],flags:{old:true},opened:new Set(['oldChest']),fired:new Set(['oldEvent']),inside:new Set(),slain:new Map(),keys:new Set()};",
 "const spr={frames:new Set([1]),dir:'left',flip:false},fsp={ready:false},CAM={},enc={visits:{}},FOOT={ax:17,ay:42},el={scene:{style:{display:'block'}},fade:{style:{opacity:'0'}},player:{style:{}}};",
 "const button={disabled:false,setAttribute(){}},document={createElement(){return {setAttribute(){},append(){},querySelector(){return button}}},body:{append(){}}};",
 "const views=new Set();const window={LoadCoordinator:{current:t=>t===generation,retry(){}},LoadingView:{open:k=>views.add(k),close:k=>views.delete(k),async settle(){if(fault==='settle')throw Error('settle')}}};const LoadCoordinator=window.LoadCoordinator;",
 "const hooks={onEnter(){if(fault==='hook')throw Error('hook')}};const performance={now:()=>0},FieldNavigation={cancel(){}};",
 "function mount(m){mounts++;if(fault==='mount'&&m===newMap)throw Error('mount');S.map=m;S.mapId=m.id;S.forest={blocked:(x,y)=>m===newMap&&opts.wall&&x>=120&&x<=160}}function unmount(){unmounts++;S.map=null;S.forest=null}",
 "async function loadMap(id){if(opts.hold&&id==='new')await waiting;if(fault==='load')throw Error('load');return id==='old'?oldMap:newMap}const ForestLoader={async prepare(){if(fault==='prepare')throw Error('prepare')}};",
 "async function setFade(){}function fadeMs(){return 0}function render(){}function startLoop(){}function skinFiona(){}function mountPlayerSprite(){}function mountFionaSprite(){}",
 actual,
 "return {enter,cancelPendingEnter,resolveHold,fail:v=>fault=v,supersede:()=>generation++,get state(){return {map:S.mapId,x:S.x,y:S.y,active:S.active,busy:S.busy,entry:!!entry,recoveryRequired,opened:[...S.opened],fired:[...S.fired],dir:spr.dir,mounts,unmounts,views:views.size,error:!!entryErrorPanel&&!entryErrorPanel.hidden}}};"
 ].join('\n'))({fault,wall,old,hold});
 }
 const dest={map:'new',x:96,y:96,verifyReachable:true,facing:{dir:'right',flip:true},loadToken:7};
 async function rejected(p){let failed=false;try{await p}catch(_){failed=true}eq(failed,true)}
 let x=fixture();await x.enter(dest);eq(x.state.map,'new');eq(x.state.x,96);eq(x.state.y,96);eq(x.state.dir,'right');eq(x.state.active,true);eq(x.state.entry,false);eq(x.state.recoveryRequired,false);eq(x.state.opened,['oldChest']);eq(x.state.views,0);
 for(const point of [{x:140,y:96},{x:224,y:96},{x:-1,y:96},{x:999,y:96}]){
  x=fixture({wall:true});await x.enter({...dest,...point});eq(x.state.x,32);eq(x.state.y,32);eq(x.state.active,true);eq(x.state.recoveryRequired,false);
 }
 for(const fault of ['load','prepare','mount','settle']){
  x=fixture({fault});await rejected(x.enter(dest));eq(x.state.map,'old');eq(x.state.x,64);eq(x.state.y,64);eq(x.state.active,true);eq(x.state.entry,false);eq(x.state.recoveryRequired,false);eq(x.state.opened,['oldChest']);eq(x.state.fired,['oldEvent']);eq(x.state.views,0);eq(x.state.error,true);
  x.fail(null);await x.enter(dest);eq(x.state.map,'new');eq(x.state.error,false);eq(x.state.active,true);
 }
 x=fixture({fault:'hook'});await rejected(x.enter(dest));eq(x.state.recoveryRequired,true);eq(x.state.active,false);eq(x.state.busy,true);eq(x.state.entry,false);
 x=fixture({fault:'load',old:false});await rejected(x.enter(dest));eq(x.state.recoveryRequired,true);eq(x.state.active,false);
 x=fixture({hold:true});const pending=x.enter(dest);await Promise.resolve();await Promise.resolve();x.cancelPendingEnter();x.supersede();x.resolveHold();await rejected(pending);eq(x.state.map,'old');eq(x.state.active,true);eq(x.state.entry,false);eq(x.state.recoveryRequired,false);eq(x.state.views,0);
 // Characterization: load-token invalidation alone leaves pending entry protected until explicit cancel.
 x=fixture({hold:true});const stale=x.enter(dest);await Promise.resolve();await Promise.resolve();x.supersede();x.resolveHold();await rejected(stale);eq(x.state.map,'old');eq(x.state.entry,true);eq(x.state.active,false);x.cancelPendingEnter();eq(x.state.entry,false);eq(x.state.active,true);
 log(JSON.stringify({assertions:count,status:'PASS'}));return {assertions:count};
}
if(require.main===module){const cp=require('node:child_process'),assert=require('node:assert/strict');const b=cp.execFileSync('git',['show',PIN.ref+':'+PIN.path],{maxBuffer:2*1024*1024});assert.equal(cp.execFileSync('git',['hash-object','--stdin'],{input:b,encoding:'utf8'}).trim(),PIN.sha);verify(b.toString('utf8')).catch(e=>{console.error(e);process.exitCode=1})}
module.exports={verify,PIN};
