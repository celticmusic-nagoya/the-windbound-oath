"""Read-only provisional terrain survey; no scene save or geometry edits."""
import argparse, hashlib, json, math, unittest
from pathlib import Path


def survey(bounds, hit, n=15):
    x0,y0,x1,y1=map(float,bounds)
    if n<2 or not all(map(math.isfinite,(x0,y0,x1,y1))) or x1<=x0 or y1<=y0:
        raise ValueError('invalid survey grid')
    dx,dy=(x1-x0)/(n-1),(y1-y0)/(n-1)
    rows=[]
    for j in range(n):
        row=[]
        for i in range(n):
            z=hit(x0+i*dx,y0+j*dy)
            if z is None or not math.isfinite(z): raise ValueError('missing terrain hit')
            row.append(float(z))
        rows.append(row)
    # Trapezoidal nodal quadrature, approximate separate positive/negative volumes.
    samples=[(z,dx*dy*(.5 if i in (0,n-1) else 1)*(.5 if j in (0,n-1) else 1)) for j,row in enumerate(rows) for i,z in enumerate(row)]
    area=sum(w for z,w in samples)
    level=sum(z*w for z,w in samples)/area
    return dict(bounds=bounds,n=n,dx=dx,dy=dy,heights=rows,area_BU2=area,balanced_flat_level_BU=level,cut_BU3=sum(max(z-level,0)*w for z,w in samples),fill_BU3=sum(max(level-z,0)*w for z,w in samples),max_cut_BU=max(z-level for z,w in samples),max_fill_BU=max(level-z for z,w in samples),status='PROVISIONAL_SURVEY_ONLY')


def sha(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def native(args):
    import bpy
    from mathutils import Vector
    source=Path(args.blend).resolve(); out=Path(args.output).resolve()
    if source==out or out.exists(): raise ValueError('output must be a new file')
    if sha(source)!=args.sha256: raise ValueError('source SHA mismatch')
    if bpy.app.version_string!='5.3.0' or bpy.app.build_hash.decode()!='02f0899d78e3': raise ValueError('unqualified Blender build')
    bpy.context.preferences.filepaths.use_scripts_auto_execute=False
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
    deps=bpy.context.evaluated_depsgraph_get()
    objects=[bpy.data.objects[name].evaluated_get(deps) for name in args.ground]
    if any(o.type!='MESH' for o in objects): raise ValueError('ground must be mesh')
    def hit(x,y):
        zs=[]
        for o in objects:
            inv=o.matrix_world.inverted()
            origin=inv@Vector((x,y,args.z_top)); end=inv@Vector((x,y,args.z_bottom)); ray=end-origin
            ok,point,_,_=o.ray_cast(origin,ray.normalized(),distance=ray.length)
            if ok: zs.append((o.matrix_world@point).z)
        return max(zs) if zs else None
    if not args.z_top>args.z_bottom: raise ValueError('invalid ray bounds')
    blueprint=json.loads(Path(args.blueprint).read_text())
    result={z['id']:survey(z['bounds'],hit,args.n) for z in blueprint['reservations']}
    if sha(source)!=args.sha256: raise ValueError('source changed')
    with out.open('x') as f: json.dump(dict(source_sha256=args.sha256,blueprint_sha256=sha(args.blueprint),ground=args.ground,ray_bounds=[args.z_bottom,args.z_top],blender=bpy.app.version_string,zones=result,limitations=['nodal quadrature approximation','flat balanced plane only','no collision or protected-object clearance assessment','D4/G1-G4 not passed']),f,indent=2,allow_nan=False)


class Test(unittest.TestCase):
    def test_flat(self):
        q=survey([0,0,10,4],lambda x,y:3); self.assertEqual(q['cut_BU3'],0); self.assertAlmostEqual(q['fill_BU3'],0)
    def test_plane(self):
        q=survey([0,0,10,4],lambda x,y:.4*x,15); self.assertAlmostEqual(q['cut_BU3'],20); self.assertAlmostEqual(q['fill_BU3'],20); self.assertAlmostEqual(q['max_cut_BU'],2)
    def test_offset(self):
        a=survey([0,0,10,4],lambda x,y:.4*x); b=survey([0,0,10,4],lambda x,y:100+.4*x); self.assertAlmostEqual(a['cut_BU3'],b['cut_BU3'])
    def test_missing(self):
        with self.assertRaises(ValueError): survey([0,0,1,1],lambda x,y:None)
    def test_nan(self):
        with self.assertRaises(ValueError): survey([0,0,1,1],lambda x,y:float('nan'))
    def test_bounds(self):
        with self.assertRaises(ValueError): survey([1,0,0,1],lambda x,y:0)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--self-test',action='store_true'); p.add_argument('--blend'); p.add_argument('--sha256'); p.add_argument('--blueprint'); p.add_argument('--output'); p.add_argument('--ground',nargs='+'); p.add_argument('--z-top',type=float); p.add_argument('--z-bottom',type=float); p.add_argument('--n',type=int,default=15)
    a=p.parse_args()
    if a.self_test: unittest.main(argv=['terrain_grade'],verbosity=2)
    else:
        if any(v is None for v in (a.blend,a.sha256,a.blueprint,a.output,a.ground,a.z_top,a.z_bottom)): p.error('native arguments required')
        native(a)
