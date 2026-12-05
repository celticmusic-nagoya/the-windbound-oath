"""BUILD candidate: shared orthographic framing and exact geometry QA.
Run with --self-test outside Blender, or in Blender with --input STATE=SHA256=PATH.
Read-only input inspection: no native saves, rendering or automatic adoption.
"""
import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def shared_camera(points, width, height, elevation=27, azimuth=-45, margin=1.07):
    """Union of world-space bounds, horizontal orthographic scale (landscape only)."""
    if not points or width < height or height <= 0 or margin < 1:
        raise ValueError('missing bounds or invalid landscape frame')
    if not all(len(p) == 3 and all(math.isfinite(x) for x in p) for p in points):
        raise ValueError('invalid coordinates')
    e, a = map(math.radians, (elevation, azimuth))
    back = (math.sin(a)*math.cos(e), -math.cos(a)*math.cos(e), math.sin(e))
    right = (math.cos(a), math.sin(a), 0.0)
    up = (-math.sin(a)*math.sin(e), math.cos(a)*math.sin(e), math.cos(e))
    axes = (right, up, back)
    bounds = [(min(dot(p, v) for p in points), max(dot(p, v) for p in points)) for v in axes]
    spans = [hi-lo for lo, hi in bounds]
    scale = max(spans[0], spans[1]*width/height)*margin
    if scale <= 0:
        raise ValueError('degenerate frame')
    center = [(lo+hi)/2 for lo, hi in bounds]
    # Front clipping plane stays outside the entire union, not an arbitrary fixed distance.
    distance = max(1.0, spans[2]/2 + 1.0)
    loc = [sum(center[j]*axes[j][i] for j in range(3))+distance*back[i] for i in range(3)]
    matrix = [[right[i], up[i], back[i], loc[i]] for i in range(3)]+[[0,0,0,1]]
    return dict(matrix_world=matrix, ortho_scale=scale, resolution=[width,height],
                clip_start=0.01, clip_end=distance+spans[2]/2+1.0,
                elevation_deg=elevation, azimuth_deg=azimuth)


def geometry_hash(vertices, faces):
    """Exact ordered coordinates/connectivity/winding; retopology is not equivalent here."""
    h = hashlib.sha256(b'BUILD-ordered-mesh-v1\0')
    h.update(struct.pack('<QQ', len(vertices), len(faces)))
    for v in vertices:
        h.update(struct.pack('<3d', *v))
    for f in faces:
        h.update(struct.pack('<Q', len(f)))
        for index in f:
            h.update(struct.pack('<Q', index))
    return h.hexdigest()


def compare(states):
    baseline = states['peaceful']
    result = {}
    for state, data in states.items():
        if state == 'peaceful':
            continue
        result[state] = {k: ('HOLD_MISSING' if k not in baseline or k not in data else
                             'MATCH' if baseline[k] == data[k] else 'DIFFERENT')
                         for k in sorted(set(baseline)|set(data)|{'WALLS','PLINTH','DRESSINGS','CHIMNEY'})}
    return result


def sha_file(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def inspect_native(path, sha, building, state):
    import bpy
    from mathutils import Vector
    if sha_file(path) != sha:
        raise ValueError('source SHA mismatch')
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    bpy.context.view_layer.update()
    points, hashes = [], {}
    suffix = '' if state == 'peaceful' else '_'+state.upper()
    expected = {'GEO_'+building+'_'+part+suffix: part for part in ('WALLS','PLINTH','DRESSINGS','CHIMNEY')}
    for ob in bpy.context.scene.objects:
        if ob.type != 'MESH' or ob.hide_render or not ob.name.startswith('GEO_'+building+'_'):
            continue
        evaluated = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        points.extend(tuple(evaluated.matrix_world @ Vector(p)) for p in evaluated.bound_box)
        if ob.name in expected:
            me = evaluated.to_mesh()
            try:
                vs = [tuple(evaluated.matrix_world @ v.co) for v in me.vertices]
                fs = [tuple(f.vertices) for f in me.polygons]
                hashes[expected[ob.name]] = geometry_hash(vs, fs)
            finally:
                evaluated.to_mesh_clear()
    if not points:
        raise ValueError('no matching render mesh')
    # Preserve missing components explicitly; do not count a missing pair as MATCH.
    return points, hashes, sha_file(path)


def self_test():
    from itertools import product
    pts = list(product((-4, 2), (-1, 8), (0, 7))) + [(12, -3, 2)]
    count = 0
    for w,h in ((1280,960),(800,360),(1280,1280)):
        for az in (-45,0,90,180):
            c = shared_camera(pts,w,h,azimuth=az)
            m = c['matrix_world']; s = c['ortho_scale']
            assert c == shared_camera(list(reversed(pts)),w,h,azimuth=az)
            for p in pts:
                q = [p[i]-m[i][3] for i in range(3)]
                x,y,z = [dot(q,[m[i][j] for i in range(3)]) for j in range(3)]
                assert abs(x) <= s/2 and abs(y) <= s*h/w/2
                assert c['clip_start'] <= -z <= c['clip_end']
            count += 1
    v=[(0,0,0),(1,0,0),(0,1,0)]; f=[(0,1,2)]
    a=geometry_hash(v,f)
    assert a==geometry_hash(v,f)
    assert a!=geometry_hash(v,[(0,2,1)])
    assert a!=geometry_hash([(0,0,0),(1.001,0,0),(0,1,0)],f)
    assert compare({'peaceful':{'WALLS':a,'PLINTH':a},'burning':{'WALLS':a,'CHIMNEY':a}})=={'burning':{'CHIMNEY':'HOLD_MISSING','PLINTH':'HOLD_MISSING','DRESSINGS':'HOLD_MISSING','WALLS':'MATCH'}}
    count += 4
    for bad in ([],[(float('nan'),0,0)],[(0,0,0)]):
        try:
            shared_camera(bad,800,600)
        except ValueError:
            count += 1
        else:
            raise AssertionError('invalid bounds accepted')
    print(f'{count} synthetic checks PASS; Blender native QA NOT_RUN')


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--self-test',action='store_true')
    ap.add_argument('--input',action='append',default=[])
    ap.add_argument('--building')
    ap.add_argument('--out',type=Path)
    args=ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:])
    if args.self_test:
        self_test(); return
    if not args.building or not args.out or args.out.exists():
        ap.error('building and new output report required')
    inputs={}
    for spec in args.input:
        state,sha,path=spec.split('=',2)
        if state not in ('peaceful','burning','ruin') or state in inputs:
            ap.error('unique valid state required')
        inputs[state]=(Path(path),sha)
    if 'peaceful' not in inputs or len(inputs)<2:
        ap.error('peaceful and at least one changed state required')
    if args.out.resolve() in {p.resolve() for p,_ in inputs.values()}:
        ap.error('output must not be source')
    points, states, source = [], {}, {}
    for state,(p,sha) in inputs.items():
        pp,hh,after=inspect_native(p,sha,args.building,state)
        if after!=sha:
            raise ValueError('source changed during inspection')
        points.extend(pp); states[state]=hh; source[state]=sha
    report=dict(status='READ_ONLY_GEOMETRY_DIAGNOSTIC_NOT_ART_QA',source_sha256=source,
                camera=shared_camera(points,1280,960),fingerprints=states,comparison=compare(states))
    args.out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
