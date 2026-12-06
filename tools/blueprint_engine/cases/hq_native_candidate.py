"""Pinned CC0 body/rest skeleton qualification; no native artifact publication."""
import hashlib
import json
import math
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from blueprint_engine.tests.test_bpy_hq_native_bridge import native_bridge

SHA='8e761e6624b8f54536409135d1636da63b32486a90d4897f84e121d144f6fb4c'


def parse(raw):
    v=[]; faces=[]; markers=defaultdict(set); group=''; total=0
    for line in raw.decode('utf-8').splitlines():
        a=line.split()
        if not a: continue
        if a[0]=='v':
            p=tuple(map(float,a[1:])); assert len(p)==3 and all(map(math.isfinite,p)); v.append(p)
        elif a[0]=='g': group=' '.join(a[1:])
        elif a[0]=='f':
            q=tuple(int(i.split('/')[0])-1 for i in a[1:]); total+=1
            assert len(q)==4 and len(set(q))==4 and min(q)>=0 and max(q)<len(v)
            if group=='body': faces.append(q)
            elif group.startswith('joint-'): markers[group].update(q)
    ids=sorted(set(i for f in faces for i in f)); floor=min(v[i][1] for i in ids)
    def tr(i):
        x,y,z=v[i]; return (x*.1,-z*.1,(y-floor)*.1)
    remap={i:k for k,i in enumerate(ids)}
    coords=[tr(i) for i in ids]; faces=[tuple(remap[i] for i in f) for f in faces]
    joints={n:tuple(sum(tr(i)[k] for i in s)/len(s) for k in range(3)) for n,s in markers.items()}
    return coords,faces,joints,(len(v),total,len(coords),len(faces),len(joints))


def topology(v,fs):
    e=Counter(); orient=Counter(); adj=defaultdict(set); volume=0.
    for f in fs:
        for a,b in zip(f,f[1:]+f[:1]):
            k=tuple(sorted((a,b))); e[k]+=1; orient[k]+=1 if a<b else -1
            adj[a].add(b); adj[b].add(a)
        for i,j,k in ((f[0],f[1],f[2]),(f[0],f[2],f[3])):
            a,b,c=v[i],v[j],v[k]
            volume+=(a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6
    seen=set(); todo=[0]
    while todo:
        i=todo.pop()
        if i in seen: continue
        seen.add(i); todo.extend(adj[i]-seen)
    assert len(seen)==len(v) and all(n==2 for n in e.values()) and not any(orient.values()) and math.isfinite(volume) and volume>0
    return dict(edges=len(e),volume_m3=volume,connected=True)


def bones_from(j):
    bones=[]; used=set()
    def m(k):
        k='joint-'+k; used.add(k); return j[k]
    def add(n,p,a,b,d=True): bones.append(dict(name=n,parent=p,head_m=a,tail_m=b,deform=d))
    add('root',None,(0,0,0),(0,0,.15),False)
    marks=['pelvis','spine-4','spine-3','spine-2','spine-1','neck','head','head-2']
    names=['pelvis','spine.lower','spine.mid','spine.upper','chest','neck','head']
    for i,n in enumerate(names): add(n,names[i-1] if i else 'root',m(marks[i]),m(marks[i+1]))
    for side in ('l','r'):
        def q(k): return m(side+'-'+k)
        def n(k): return k+'.'+side.upper()
        add(n('clavicle'),'chest',q('clavicle'),q('shoulder'))
        add(n('scapula'),'chest',q('clavicle'),q('scapula'),False)
        add(n('upper_arm'),n('clavicle'),q('shoulder'),q('elbow'))
        add(n('forearm'),n('upper_arm'),q('elbow'),q('hand'))
        add(n('hand'),n('forearm'),q('hand'),q('hand-3'))
        for d in range(1,6):
            p=n('hand')
            if d>1:
                t=n(f'metacarpal.{d}'); add(t,p,q('hand-3'),q(f'finger-{d}-1')); p=t
            for k in range(1,4):
                t=n(f'finger.{d}.{k}'); add(t,p,q(f'finger-{d}-{k}'),q(f'finger-{d}-{k+1}')); p=t
        add(n('thigh'),'pelvis',q('upper-leg'),q('knee'))
        add(n('shin'),n('thigh'),q('knee'),q('ankle'))
        bases=[q(f'toe-{d}-1') for d in range(1,6)]
        add(n('foot'),n('shin'),q('ankle'),tuple(sum(a[k] for a in bases)/5 for k in range(3)))
        for d in range(1,6):
            p=n('foot')
            for k in range(1,3 if d==1 else 4):
                t=n(f'toe.{d}.{k}'); add(t,p,q(f'toe-{d}-{k}'),q(f'toe-{d}-{k+1}')); p=t
    assert (len(bones),sum(b['deform'] for b in bones),len(used))==(90,87,104)
    return bones


def main(path):
    raw=Path(path).read_bytes()
    if len(raw)!=1749303 or hashlib.sha256(raw).hexdigest()!=SHA: raise ValueError('source identity mismatch')
    v,f,j,counts=parse(raw)
    assert counts==(19158,18486,13380,13378,125)
    t=topology(v,f); bones=bones_from(j)
    with tempfile.TemporaryDirectory(prefix='hq-native-') as tmp:
        q=native_bridge(v,f,bones,Path(tmp)/'candidate.blend')
        q.update(source_sha256=SHA,source_topology=t,markers=len(j),deform_bones=87)
        print('TWO_HQ_REAL_NATIVE '+json.dumps(q,allow_nan=False),flush=True)
        from blueprint_engine.cases.hq_native_skin import qualify_skin
        qualify_skin(Path(tmp)/'skin_candidate.blend')


if __name__=='__main__': main(sys.argv[1])
