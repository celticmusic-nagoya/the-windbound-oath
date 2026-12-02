"""Read-only terrain survey overlap diagnostic; no geometry changes."""
import math


def classify(hits, tolerance):
    """Classify top hits per distinct mesh, in provisional world BU."""
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError('invalid overlap tolerance')
    hits = dict(hits)
    if any(not math.isfinite(z) for z in hits.values()):
        raise ValueError('non-finite terrain hit')
    if not hits:
        return 'MISSING', None
    spread = max(hits.values()) - min(hits.values())
    if len(hits) == 1:
        return 'SINGLE', spread
    return ('CONFLICT' if spread > tolerance else 'COINCIDENT'), spread


def scan(bounds, sample, n=15, tolerance=0.01):
    """Collect every sampled cross-mesh overlap before computing earthworks."""
    x0, y0, x1, y1 = map(float, bounds)
    if n < 2 or not all(map(math.isfinite, (x0,y0,x1,y1))) or x1 <= x0 or y1 <= y0:
        raise ValueError('invalid survey grid')
    classify({}, tolerance)
    counts = dict.fromkeys(('MISSING', 'SINGLE', 'COINCIDENT', 'CONFLICT'), 0)
    rows, exceptions = [], []
    for j in range(n):
        row = []
        y = y0 + j*(y1-y0)/(n-1)
        for i in range(n):
            x = x0 + i*(x1-x0)/(n-1)
            hits = dict(sample(x,y))
            kind, spread = classify(hits, tolerance)
            counts[kind] += 1
            row.append(max(hits.values()) if hits else None)
            if kind != 'SINGLE':
                exceptions.append(dict(i=i,j=j,x=x,y=y,kind=kind,hits=hits,spread_BU=spread))
        rows.append(row)
    return dict(n=n, bounds=list(bounds), tolerance_BU=tolerance, counts=counts,
                exceptions=exceptions, top_heights=rows,
                earthworks_eligible=not (counts['MISSING'] or counts['CONFLICT']),
                limitations=['top hit per mesh only; internal stacked faces not detected',
                             'sample grid only; between-sample conflicts not excluded',
                             'tolerance provisional; no collision or adoption QA'])


def native(args):
    import json
    from pathlib import Path
    import bpy
    from mathutils import Vector
    from terrain_grade import sha
    source, blueprint, output = map(lambda p: Path(p).resolve(), (args.blend,args.blueprint,args.output))
    if output.exists() or output in (source, blueprint):
        raise ValueError('output must be a new file')
    if sha(source) != args.sha256 or sha(blueprint) != args.blueprint_sha256:
        raise ValueError('input SHA mismatch')
    if bpy.app.version_string != '5.3.0' or bpy.app.build_hash.decode() != '02f0899d78e3':
        raise ValueError('unqualified Blender build')
    if not all(map(math.isfinite,(args.z_top,args.z_bottom))) or args.z_top <= args.z_bottom:
        raise ValueError('invalid ray bounds')
    if len(set(args.ground)) != len(args.ground):
        raise ValueError('duplicate ground names')
    bpy.context.preferences.filepaths.use_scripts_auto_execute = False
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
    deps = bpy.context.evaluated_depsgraph_get()
    objects = [bpy.data.objects[name].evaluated_get(deps) for name in args.ground]
    if any(o.type != 'MESH' for o in objects):
        raise ValueError('ground must be mesh')
    prepared = [(name,o,o.matrix_world.inverted()) for name,o in zip(args.ground,objects)]
    def sample(x,y):
        hits = {}
        for name,o,inv in prepared:
            origin = inv @ Vector((x,y,args.z_top))
            end = inv @ Vector((x,y,args.z_bottom))
            ray = end-origin
            ok,point,_,_ = o.ray_cast(origin,ray.normalized(),distance=ray.length)
            if ok:
                hits[name] = (o.matrix_world @ point).z
        return hits
    zones = json.loads(blueprint.read_text())['reservations']
    if not zones or len({z['id'] for z in zones}) != len(zones):
        raise ValueError('empty or duplicate zone IDs')
    reports = {z['id']:scan(z['bounds'],sample,args.n,args.tolerance) for z in zones}
    if sha(source) != args.sha256 or sha(blueprint) != args.blueprint_sha256:
        raise ValueError('input changed')
    eligible = all(r['earthworks_eligible'] for r in reports.values())
    with output.open('x') as f:
        json.dump(dict(source_sha256=args.sha256,blueprint_sha256=args.blueprint_sha256,
                       ground=args.ground,ray_bounds=[args.z_bottom,args.z_top],
                       blender=bpy.app.version_string,build=bpy.app.build_hash.decode(),
                       coordinate_space='asset-local-provisional',zones=reports,
                       earthworks_eligible=eligible),f,indent=2,allow_nan=False)
    return 0 if eligible else 2


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('blend','sha256','blueprint','blueprint-sha256','output'):
        p.add_argument('--'+key,required=True)
    p.add_argument('--ground',nargs='+',required=True)
    p.add_argument('--z-top',type=float,required=True)
    p.add_argument('--z-bottom',type=float,required=True)
    p.add_argument('--n',type=int,default=15)
    p.add_argument('--tolerance',type=float,default=.01)
    raise SystemExit(native(p.parse_args()))
