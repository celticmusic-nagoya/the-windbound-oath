'use strict';
function diff(a,b){const w=b.length+1,d=new Uint16Array((a.length+1)*w);for(let i=a.length-1;i>=0;i--)for(let j=b.length-1;j>=0;j--)d[i*w+j]=a[i]===b[j]?1+d[(i+1)*w+j+1]:Math.max(d[(i+1)*w+j],d[i*w+j+1]);let i=0,j=0,h=[],cur=null;while(i<a.length||j<b.length){if(i<a.length&&j<b.length&&a[i]===b[j]){if(cur){h.push(cur);cur=null}i++;j++;continue}if(!cur)cur={start:i,end:i,lines:[]};if(j<b.length&&(i===a.length||d[i*w+j+1]>=d[(i+1)*w+j]))cur.lines.push(b[j++]);else{cur.end=++i}}if(cur)h.push(cur);return h}
function merge(base,main,owner){
 const a=base.split('\n'),m=diff(a,main.split('\n')),o=diff(a,owner.split('\n'));
 const conflicts=[];
 for(const x of m)for(const y of o){
  const overlap=x.start===x.end&&y.start===y.end?x.start===y.start:x.start===x.end?x.start>y.start&&x.start<y.end:y.start===y.end?y.start>x.start&&y.start<x.end:x.start<y.end&&y.start<x.end;
  if(overlap)conflicts.push({main:x,owner:y});
 }
 if(conflicts.length)throw Error('overlap '+JSON.stringify(conflicts));
 const hunks=[...m,...o].sort((x,y)=>x.start-y.start||x.end-y.end);
 let pos=0;const out=[];for(const h of hunks){if(h.start<pos)throw Error('hunk order');out.push(...a.slice(pos,h.start),...h.lines);pos=h.end}out.push(...a.slice(pos));
 return {text:out.join('\n'),mainHunks:m.length,ownerHunks:o.length};
}
function verify(files){
 let n=0;const eq=(a,b)=>{if(a!==b)throw Error(JSON.stringify({n,a,b}));n++};const has=(s,t)=>eq(s.includes(t),true);
 const results=files.map(f=>{const x=merge(f.base,f.main,f.owner);const a=x.text.split('\n');eq(merge(f.base,f.owner,f.main).text,x.text);eq(merge(f.base,f.main,f.base).text,f.main);eq(merge(f.base,f.base,f.owner).text,f.owner);
 for(const h of diff(f.base.split('\n'),f.main.split('\n')))if(h.lines.length)has(x.text,h.lines.join('\n'));
 for(const h of diff(f.base.split('\n'),f.owner.split('\n')))if(h.lines.length)has(x.text,h.lines.join('\n'));
 if(f.path.endsWith('.html')){for(const m of x.text.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g))if(m[1].trim()&&!/application\/ld\+json/.test(m[0])){new Function(m[1]);n++}}
 else{new Function(x.text);n++}return {...x,path:f.path,lines:a.length}});
 const [i,m,t]=results.map(x=>x.text);
 for(const v of ["if(!window.WINDBOUND_DEV||","if(window.WINDBOUND_DEV)$('#nDevKill')","if(window.WINDBOUND_DEV)$('#rbDevKill')","if(!window.WINDBOUND_DEV)return false;","js/runtime-environment.js?v=20261126dev01","js/title-screen.js?v=20261126dev01","css/save-slots.css?v=20261114slots20","function saveGrowthData(slot=selectedSaveSlot)","async function loadGrowthData(slot=selectedSaveSlot)","inspectHiddenCheckpointField","SaveSlots.save(empty.slot,source)"])has(i,v);
 for(const v of ["if(window.WINDBOUND_DEV===false)return false;","if(window.WINDBOUND_DEV===false)return 0;","devClearMonsters(){if(window.WINDBOUND_DEV===false)return;","checkpointHazards,checkpointRecovery","recovery-action-and-exit-unverified"])has(m,v);
 for(const v of ["skip=window.WINDBOUND_DEV!==false&&","function validSlots()","function openSlotSelector()","function returnToTitle({openLoad=false}","void SaveContinue.start(raw)"])has(t,v);
 eq(merge('a\nb\nc','a\nB\nc','a\nb\nX\nc').text,'a\nB\nX\nc');
 let blocked=false;try{merge('a\nb','a\nB','a\nC')}catch{blocked=true}eq(blocked,true);
 return {n,results};
}
module.exports={merge,verify};
