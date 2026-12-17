"""P04-D: independent metric audit of emitted synthetic P04-C skin poses.
No protected input, publication of native bytes, or workflow changes.
A successful test means the audit executed, not that all geometry passed.
"""
import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from . import test_bpy_plain_walk_variants as p04c

BASE_SHA='1371ec97e8e7a74444e9e0fc6b33ec25cb6ff8bb4ab6c72ce3da7c8ec5798966'
AUDIT=r'''
    # Evaluate independently from the ankle/pivot assertions, after native reopen.
    import numpy as np
    from mathutils.bvhtree import BVHTree
    def nonadjacent_hits(coords, triangles):
        tree=BVHTree.FromPolygons(coords,triangles,all_triangles=True,epsilon=0.0)
        raw=np.asarray(tree.overlap(tree),dtype=np.int64).reshape(-1,2)
        raw=raw[raw[:,0]<raw[:,1]]
        if not len(raw):return set()
        ti=np.asarray(triangles,dtype=np.int64)
        a=ti[raw[:,0]];b=ti[raw[:,1]]
        shared=np.any(a[:,:,None]==b[:,None,:],axis=(1,2))
        return set(map(tuple,raw[~shared].tolist()))
    # Crossing positive control, separated negative control, adjacent exclusion.
    ct=[(0,1,2),(3,4,5)]
    cv=[(-1,-1,0),(1,-1,0),(0,1,0),(0,-.5,-1),(0,-.5,1),(0,.5,0)]
    assert nonadjacent_hits(cv,ct)=={(0,1)},'crossing detection'
    assert not nonadjacent_hits(cv[:3]+[(x,y,z+4) for x,y,z in cv[3:]],ct),'separated detection'
    assert not nonadjacent_hits(cv[:3]+[(0,0,1)],[(0,1,2),(1,0,3)]),'adjacent exclusion'
    # Keep the original triangulation fixed across frames; no pose-dependent tessellation.
    obj.data.calc_loop_triangles();triangles=[tuple(t.vertices) for t in obj.data.loop_triangles]
    tr=np.asarray(triangles,dtype=np.int64)
    ed=np.asarray([tuple(e.vertices) for e in obj.data.edges],dtype=np.int64)
    def metrics_for(coords):
        v=np.asarray([tuple(p) for p in coords],dtype=np.float64)
        assert np.isfinite(v).all()
        area=np.linalg.norm(np.cross(v[tr[:,1]]-v[tr[:,0]],v[tr[:,2]]-v[tr[:,0]]),axis=1)*.5
        lengths=np.linalg.norm(v[ed[:,1]]-v[ed[:,0]],axis=1)
        return area,lengths,nonadjacent_hits(v.tolist(),triangles)
    base_area,base_edges,baseline=metrics_for(rest)
    assert np.all(base_area>1e-12) and np.all(base_edges>1e-8)
    names=[]
    for v in obj.data.vertices:
        g=max(v.groups,key=lambda g:g.weight)
        names.append(obj.vertex_groups[g.group].name)
    from collections import Counter
    def region(tri):return Counter(names[j] for j in triangles[tri]).most_common(1)[0][0]
    def pair_label(pair):return '|'.join(sorted(region(t) for t in pair))
    frames=[];pair_counts=Counter();new_union=set();base_regions=Counter(pair_label(p) for p in baseline)
    # Integer frames every two, plus half-frame samples on fast/transition profiles.
    times=[float(i) for i in range(1,STEPS+2,2)]
    if STEPS>24 or STRIDE>.5:times += [i+.5 for i in range(1,STEPS+1,2)]
    for f in sorted(times):
        scene.frame_set(int(f),subframe=f-int(f));rr,vs=evaluated()
        area,lengths,hits=metrics_for(vs);ar=area/base_area;er=lengths/base_edges
        new=hits-baseline;new_union.update(new);pair_counts.update(pair_label(p) for p in new)
        # Author-selected conservative deformation warning thresholds, not anatomy specs.
        area_bad=int(np.count_nonzero((ar<.10)|(ar>4.0)))
        edge_bad=int(np.count_nonzero((er<.25)|(er>3.0)))
        frames.append(dict(frame=f,intersections=len(hits),new_intersections=len(new),area_min=float(ar.min()),area_max=float(ar.max()),area_p01=float(np.quantile(ar,.01)),area_p99=float(np.quantile(ar,.99)),edge_min=float(er.min()),edge_max=float(er.max()),area_warn=area_bad,edge_warn=edge_bad,collapsed=int(np.count_nonzero(area<=1e-12)),min_area_region=region(int(np.argmin(ar))),max_area_region=region(int(np.argmax(ar)))))
    # Baseline is not silently subtracted for the overall verdict. Intersection
    # counts exclude shared-vertex pairs; they may include nonadjacent touching.
    verdict='PASS' if not baseline and not new_union and not any(x['area_warn'] or x['edge_warn'] or x['collapsed'] for x in frames) else 'HOLD'
    summary=dict(audit_executed=True,geometry_verdict=verdict,scope='sampled native nonadjacent BVH triangle overlap + fixed-triangulation area and edge ratios; not continuous collision/anatomical/art QA',controls=3,triangles=len(triangles),edges=len(ed),samples=len(frames),baseline_pairs=len(baseline),baseline_regions=base_regions,new_pair_union=len(new_union),max_pairs=max(x['intersections'] for x in frames),max_new_pairs=max(x['new_intersections'] for x in frames),affected_samples=sum(x['new_intersections']>0 for x in frames),worst_frame=max(frames,key=lambda x:x['new_intersections'])['frame'],new_pair_regions=pair_counts.most_common(12),area_min=min(x['area_min'] for x in frames),area_max=max(x['area_max'] for x in frames),edge_min=min(x['edge_min'] for x in frames),edge_max=max(x['edge_max'] for x in frames),area_warn=sum(x['area_warn'] for x in frames),edge_warn=sum(x['edge_warn'] for x in frames),collapsed=sum(x['collapsed'] for x in frames),worst_area_frame=min(frames,key=lambda x:x['area_min'])['frame'],worst_area_region=min(frames,key=lambda x:x['area_min'])['min_area_region'])
    (out/'deformation_audit.json').write_text(json.dumps(dict(summary=summary,frames=frames),sort_keys=True))
    print('TWO_PLAIN_RIG_P04D '+json.dumps(summary,separators=(',',':')),flush=True)
'''

def worker_source(profile):
    assert hashlib.sha256(Path(p04c.__file__).read_bytes()).hexdigest()==BASE_SHA
    s=p04c.worker_source(profile)
    anchor="\nif __name__=='__main__':build(sys.argv[1])"
    assert s.count(anchor)==1
    s=s.replace(anchor,'\n'+AUDIT+anchor)
    compile(s,'P04D worker','exec')
    return s

class PlainDeformationAuditTest(unittest.TestCase):
    def test_native_deformation_audit(self):
        for label,profile in p04c.PROFILES.items():
            with self.subTest(label=label),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);worker=root/'worker.py';worker.write_text(worker_source(profile));out=root/'out'
                p=subprocess.run([sys.executable,'-I',str(worker),str(out)],capture_output=True,text=True,timeout=480)
                self.assertEqual(p.returncode,0,(p.stdout+p.stderr)[-20000:])
                q=json.loads((out/'deformation_audit.json').read_text());a=q['summary']
                self.assertTrue(a['audit_executed']);self.assertIn(a['geometry_verdict'],('PASS','HOLD'))
                self.assertEqual(a['controls'],3);self.assertEqual(len(q['frames']),a['samples'])
                print('TWO_PLAIN_RIG_P04D '+json.dumps(dict(label=label,**a),separators=(',',':')),flush=True)
