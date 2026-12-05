"""P04-D2: preserve topology; test rest relaxation and adjacency weight regularization.
The prior exact P04D audit remains immutable. Geometry HOLD is a valid finding.
No protected art or binary publication.
"""
import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from . import test_bpy_plain_deformation_audit as p04d

BASE_SHA='e6d45ef015fbca5caa129a1c15a8ce423fe5be36d94dcf24a05a1a23fa4d2557'
SMOOTH=r'''
    # Bounded rest-surface relaxation BEFORE transfer of weights.
    import numpy as np
    ei=np.array([tuple(e.vertices) for e in mesh.edges],dtype=np.int64)
    src=np.concatenate([ei[:,0],ei[:,1]]);dst=np.concatenate([ei[:,1],ei[:,0]])
    degree=np.bincount(src,minlength=len(mesh.vertices)).astype(np.float64)
    assert degree.min()>0
    def neighbor_average(values):
        result=np.zeros_like(values);np.add.at(result,src,values[dst]);return result/degree[:,None]
    original_xyz=np.asarray([tuple(v.co) for v in mesh.vertices],dtype=np.float64)
    xyz=original_xyz.copy()
    if REPAIR_GEOMETRY:
        # A little contraction, then non-shrinking paired Laplacian passes.
        for amount in (.35,.35,.45,-.47,.45,-.47,.45,-.47,.45,-.47):
            xyz+=amount*(neighbor_average(xyz)-xyz)
    rest_change=float(np.linalg.norm(xyz-original_xyz,axis=1).max())
    assert rest_change<.03,rest_change
    mesh.vertices.foreach_set('co',xyz.astype(np.float32).ravel());mesh.update()
'''
WEIGHTS=r'''
    # Smooth local weight gradients on the connected surface. Do not change
    # geometry or the existing bone contract. Keep four normalized influences.
    group_names=[n for n,_,_,_ in BONES if n!='root'];group_index={n:i for i,n in enumerate(group_names)}
    matrix=np.zeros((len(verts),len(group_names)),dtype=np.float64)
    for i,row in enumerate(weights):
        for n,w in row.items():matrix[i,group_index[n]]=w
    initial_weights=matrix.copy()
    if REPAIR_WEIGHTS:
        for _ in range(6):matrix=.60*matrix+.40*neighbor_average(matrix)
        top=np.argsort(-matrix,axis=1,kind='stable')[:,:4]
        keep=np.zeros_like(matrix);np.put_along_axis(keep,top,np.take_along_axis(matrix,top,axis=1),axis=1)
        matrix=keep/keep.sum(axis=1,keepdims=True)
    weight_change=float(np.abs(matrix-initial_weights).sum(axis=1).max())
    obj.vertex_groups.clear()
    for n in group_names:obj.vertex_groups.new(name=n)
    weights=[]
    for i,row in enumerate(matrix):
        w={group_names[j]:float(row[j]) for j in np.flatnonzero(row>0)};weights.append(w)
        assert 1<=len(w)<=4 and abs(sum(w.values())-1)<1e-8
        for n,val in w.items():obj.vertex_groups[n].add([i],val,'REPLACE')
'''
CROSS=r'''
    def strict_hits(coords,hits):
        if not hits:return set()
        pairs=np.asarray(sorted(hits),dtype=np.int64)
        vs=np.asarray([tuple(v) for v in coords],dtype=np.float64)
        def one(a,b):
            origin=b[:,0];u=b[:,1]-origin;v=b[:,2]-origin
            normal=np.cross(u,v);norm=np.linalg.norm(normal,axis=1)
            n=normal/np.maximum(norm[:,None],1e-30)
            ds=np.sum((a-origin[:,None,:])*n[:,None,:],axis=2);s0=ds;s1=np.roll(ds,-1,axis=1)
            eps=1e-7;straddle=((s0>eps)&(s1<-eps))|((s0<-eps)&(s1>eps))
            den=s0-s1;tt=np.divide(s0,den,out=np.zeros_like(den),where=np.abs(den)>eps)
            p=a+tt[:,:,None]*(np.roll(a,-1,axis=1)-a)-origin[:,None,:]
            uu=np.sum(u*u,axis=1);uv=np.sum(u*v,axis=1);vv=np.sum(v*v,axis=1)
            pu=np.sum(p*u[:,None,:],axis=2);pv=np.sum(p*v[:,None,:],axis=2);d=uu*vv-uv*uv
            s=np.divide(vv[:,None]*pu-uv[:,None]*pv,d[:,None],out=np.zeros_like(pu),where=d[:,None]>1e-24)
            r=np.divide(uu[:,None]*pv-uv[:,None]*pu,d[:,None],out=np.zeros_like(pv),where=d[:,None]>1e-24)
            au=norm/np.maximum(np.linalg.norm(v,axis=1),1e-30);av=norm/np.maximum(np.linalg.norm(u,axis=1),1e-30);aw=norm/np.maximum(np.linalg.norm(v-u,axis=1),1e-30)
            inside=(s*au[:,None]>eps)&(r*av[:,None]>eps)&((1-s-r)*aw[:,None]>eps)
            return np.any(straddle&inside,axis=1)&(norm>1e-12)&(d>1e-24)
        a=vs[tr[pairs[:,0]]];b=vs[tr[pairs[:,1]]]
        return set(map(tuple,pairs[one(a,b)|one(b,a)].tolist()))
    # Reuse actual crossing, touch and separation fixtures for this narrow phase.
    old_tr=tr;tr=np.asarray(ct,dtype=np.int64)
    assert strict_hits(cv,{(0,1)})=={(0,1)}
    assert not strict_hits(cv[:3]+[(0,0,0),(.2,0,1),(0,.2,1)],{(0,1)})
    assert not strict_hits(cv[:3]+[(x,y,z+4) for x,y,z in cv[3:]],{(0,1)})
    tr=old_tr
    baseline_strict=strict_hits(rest,baseline);strict_rows=[]
'''

def replace_once(s,a,b):
    assert s.count(a)==1,(a[:100],s.count(a));return s.replace(a,b)


def worker_source(profile,geo=True,weight=True):
    assert hashlib.sha256(Path(p04d.__file__).read_bytes()).hexdigest()==BASE_SHA
    s=p04d.worker_source(profile)
    s='REPAIR_GEOMETRY='+repr(geo)+'\nREPAIR_WEIGHTS='+repr(weight)+'\n'+s
    s=replace_once(s,'    mesh=obj.data\n    # Rebuild groups;', '    mesh=obj.data\n'+SMOOTH+'    # Rebuild groups;')
    s=replace_once(s,'    # All vertices must form one connected, closed surface.',WEIGHTS+'    # All vertices must form one connected, closed surface.')
    s=replace_once(s,'        raw=raw[raw[:,0]<raw[:,1]]','        raw=np.unique(np.sort(raw[raw[:,0]!=raw[:,1]],axis=1),axis=0)')
    s=replace_once(s,'    names=[]\n    for v in obj.data.vertices:',CROSS+'    names=[]\n    for v in obj.data.vertices:')
    s=replace_once(s,'        new=hits-baseline;new_union.update(new);','        strict=strict_hits(vs,hits);strict_rows.append((len(strict),len(strict-baseline_strict)))\n        new=hits-baseline;new_union.update(new);')
    s=replace_once(s,"    (out/'deformation_audit.json').write_text", "    summary.update(rest_change_m=rest_change,weight_l1_change=weight_change,repair_geometry=REPAIR_GEOMETRY,repair_weights=REPAIR_WEIGHTS,baseline_strict_pairs=len(baseline_strict),max_strict_pairs=max(a for a,b in strict_rows),max_new_strict_pairs=max(b for a,b in strict_rows),strict_affected_samples=sum(b>0 for a,b in strict_rows),strict_control_cases=3)\n    (out/'deformation_audit.json').write_text")
    compile(s,'P04D2 generated worker','exec');return s

class PlainDeformationRepairTest(unittest.TestCase):
    def test_native_repair(self):
        # Baseline P04D remains separately tested in this same run. Compare
        # normal geometry-only and combined; then stress combined transition.
        for label,profile,geo,weight in [('geometry_normal',(.42,),True,False),('combined_normal',(.42,),True,True),('combined_transition',(.32,.42,.56),True,True)]:
            with self.subTest(label=label),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);worker=root/'worker.py';worker.write_text(worker_source(profile,geo,weight));out=root/'out'
                p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=480)
                self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-20000:])
                q=json.loads((out/'deformation_audit.json').read_text());a=q['summary']
                self.assertTrue(a['audit_executed']);self.assertEqual(a['strict_control_cases'],3)
                self.assertTrue(a['repair_geometry']);self.assertEqual(a['repair_weights'],weight)
                print('TWO_PLAIN_RIG_P04D2 '+json.dumps(dict(label=label,**a),separators=(',',':')),flush=True)
