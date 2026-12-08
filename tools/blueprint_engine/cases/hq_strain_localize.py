"""Locate connected strain regions by dominant skin-bone influence.
Offline diagnostic only: no Blender, no asset writes or coordinate exports.
Existing strain thresholds retained; regions are attribution hints, not causality.
"""
from collections import Counter, defaultdict
import numpy as np


def analyze(rest, posed, triangles, edges, weights):
    rest, posed = (np.asarray(x, dtype=np.float64) for x in (rest, posed))
    triangles, edges = (np.asarray(x) for x in (triangles, edges))
    n = len(rest)
    if not n or rest.shape != (n, 3) or posed.shape != rest.shape or not np.isfinite(rest).all() or not np.isfinite(posed).all():
        raise ValueError('invalid coordinates')
    for a, k in ((triangles, 3), (edges, 2)):
        if a.ndim != 2 or a.shape[1] != k or not len(a) or a.dtype.kind not in 'iu' or a.min() < 0 or a.max() >= n or any(len(set(x)) != k for x in a):
            raise ValueError('invalid connectivity')
    if len(weights) != n:
        raise ValueError('weight inventory')
    dominant = []
    for row in weights:
        row = list(row)
        if not row or len({b for b,w in row}) != len(row) or any(not isinstance(b,str) or not b or not np.isfinite(w) or w <= 0 for b,w in row) or abs(sum(w for b,w in row)-1)>1e-6:
            raise ValueError('invalid weights')
        dominant.append(min(row, key=lambda x: (-x[1], x[0]))[0])
    def metrics(p):
        a,b,c = (p[triangles[:,i]] for i in range(3))
        return np.linalg.norm(np.cross(b-a,c-a),axis=1)/2, np.linalg.norm(p[edges[:,1]]-p[edges[:,0]],axis=1)
    a0,e0 = metrics(rest); a1,e1 = metrics(posed)
    if not all(np.isfinite(x).all() for x in (a0,e0,a1,e1)) or (a0<=1e-12).any() or (e0<=1e-8).any():
        raise ValueError('degenerate rest or nonfinite metrics')
    ar,er = a1/a0,e1/e0
    fa = np.flatnonzero((ar<.1)|(ar>4)|(a1<=1e-12)); fe = np.flatnonzero((er<.25)|(er>3))
    active = set(map(int,triangles[fa].ravel())) | set(map(int,edges[fe].ravel()))
    # Connect only warning primitives; do not join disjoint defects by healthy edges.
    adj=defaultdict(set)
    for primitive in [*triangles[fa],*edges[fe]]:
        for i in primitive:
            adj[int(i)].update(int(j) for j in primitive if j!=i)
    labels={}; components=[]
    for root in sorted(active):
        if root in labels: continue
        group=len(components); todo=[root]; labels[root]=group; verts=[]
        while todo:
            i=todo.pop(); verts.append(i)
            for j in adj[i]:
                if j not in labels: labels[j]=group; todo.append(j)
        counts=Counter(dominant[i] for i in verts)
        components.append(dict(affected_vertices=len(verts),dominant_influences=dict(sorted(counts.items())),area_warnings=0,edge_warnings=0,collapsed=0))
    for i in fa:
        c=components[labels[int(triangles[i,0])]]; c['area_warnings']+=int(ar[i]<.1 or ar[i]>4); c['collapsed']+=int(a1[i]<=1e-12)
    for i in fe: components[labels[int(edges[i,0])]]['edge_warnings']+=1
    components.sort(key=lambda c:(-c['affected_vertices'], -c['area_warnings'], -c['edge_warnings'], sorted(c['dominant_influences'].items())))
    return dict(affected_vertices=len(active),regions=len(components),area_warnings=int(np.count_nonzero((ar<.1)|(ar>4))),edge_warnings=len(fe),collapsed=int(np.count_nonzero(a1<=1e-12)),components=components)
