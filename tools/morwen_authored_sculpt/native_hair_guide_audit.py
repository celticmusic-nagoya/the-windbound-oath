"""W165/W166 precision-blueprint extension: read VRoid 2.16.0 native hair records (local, private input).

Usage: python3 native_hair_guide_audit.py NATIVE.vroid OUT_DIR [--clearance-mm 4]
Outputs (private; never commit native-derived numbers publicly):
  guides.json        per-group guide rings (local y, radii at 0/90/180/270 deg) and transform
  hair_common.json   strand control points in the shared head frame (guide rotation + position)
  crown_design.json  front-strand crown clearance vs. back-hair centreline envelope and a vertical
                     correction candidate (clearance target, 0.5 per-point decay after the last point)
Wire paths are the version-scoped W112/W119/W148 inferences, not an official schema. Positions are
stored records; VRoid may regenerate strands from guide/UV records. Not D4, not adoption.
"""
import io, json, sys, zipfile
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'production_qa'))
import morwen_public_recovery_hair_records as h

def tree_get(t, f): return [v for ff, ty, v in t if ff == f]
def tree_val(t, f, default=0.0):
    x = tree_get(t, f); return x[0] if x else default

def guide(tree):
    rings = []
    for r in tree_get(tree, 1):
        y = tree_val(tree_get(r, 1)[0], 2) if tree_get(r, 1) else 0.0
        rad = {int(tree_val(e, 1)): tree_val(e, 2) for e in tree_get(r, 3)}
        rings.append([y, [rad.get(a, 0.0) for a in (0, 90, 180, 270)]])
    tr = tree_get(tree, 3)[0]; pos = tree_get(tr, 1)[0]; rot = tree_get(tr, 2)[0]
    return dict(rings=rings, pos=[tree_val(pos, i) for i in (1, 2, 3)], rot=[tree_val(rot, i) for i in (1, 2, 3)] + [tree_val(rot, 4, 0.0)])

def qrot(q, v):
    u = np.array(q[:3]); w = q[3]; return v + 2 * np.cross(u, np.cross(u, v) + w * v)

def read(native):
    raw = zipfile.ZipFile(io.BytesIO(native)).read('v1model/data.bin')
    by, _ = h.index_top(h.parse(raw)); guides = {}; common = {}
    for name in (h.FRONT, h.BACK):
        for g in h.group_records(by[name]):
            gid = h.txt(h.one(g, 1)); G = guide(h.guide_tree(h.one(g, 6))); G['category'] = name; guides[gid] = G
            for s in h.many(g, 5):
                z = h.path(s, 3, 1)
                pts = np.array([[h.fl(h.one(k, 1), i) for i in (1, 2, 3)] for k in h.many(z, 4)])
                P = np.array([qrot(G['rot'], p) + np.array(G['pos']) for p in pts])
                common.setdefault(name, []).append(dict(group=gid, label=h.txt(h.path(z, 7, 4)), points=P.tolist()))
    return guides, common

def crown(common, clearance=0.004, zone=0.19, radius=0.01):
    dense = []
    for s in common[h.BACK]:
        P = np.array(s['points'])
        for a, b in zip(P[:-1], P[1:]): dense.extend(a + (b - a) * t for t in np.linspace(0, 1, 10))
    B = np.array(dense)
    def env(p):
        m = (np.hypot(B[:, 0] - p[0], B[:, 2] - p[2]) < radius) & (B[:, 1] > zone)
        return float(B[m, 1].max()) if m.any() and p[1] > zone else None
    rows = []
    for s in common[h.FRONT]:
        P = np.array(s['points']); d = np.zeros(len(P)); before = []
        for k, p in enumerate(P):
            e = env(p); before.append(None if e is None else p[1] - e)
            if e is not None and p[1] - e > clearance: d[k] = -(p[1] - e - clearance)
        last = max([k for k in range(len(P)) if d[k]], default=-1)
        for k in range(last + 1, len(P)): d[k] = d[k - 1] * 0.5
        Q = P.copy(); Q[:, 1] += d
        after = [None if (e := env(q)) is None else q[1] - e for q in Q]
        mm = lambda xs: [None if x is None else round(x * 1000, 2) for x in xs]
        rows.append(dict(group=s['group'], label=s['label'], clearance_before_mm=mm(before), delta_y_mm=[round(x * 1000, 2) for x in d], clearance_after_mm=mm(after), points_after=Q.tolist()))
    return dict(clearance_mm=clearance * 1000, zone_y=zone, envelope_radius=radius, rows=rows)

if __name__ == '__main__':
    native = Path(sys.argv[1]).read_bytes(); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    c = float(sys.argv[sys.argv.index('--clearance-mm') + 1]) / 1000 if '--clearance-mm' in sys.argv else 0.004
    guides, common = read(native)
    (out / 'guides.json').write_text(json.dumps(guides, indent=1))
    (out / 'hair_common.json').write_text(json.dumps(common))
    design = crown(common, c); (out / 'crown_design.json').write_text(json.dumps(design, indent=1))
    for r in design['rows']: print(r['group'][:8], r['label'], 'before', r['clearance_before_mm'][:3], 'delta', r['delta_y_mm'][:3])
