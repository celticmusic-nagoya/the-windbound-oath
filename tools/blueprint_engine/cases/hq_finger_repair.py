"""Original P01-HQ A-prime row repair planner. No bpy, I/O or external data.
Caller must verify upstream pins, identical original vertex remap and actual body
inventory before using this module. Apply only to an isolated disposable candidate.
"""
from collections import Counter
import math


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate_row(row, names, deform, allow_overflow=False):
    seen = set()
    positive = []
    for name, weight in row:
        require(name in names and name not in seen, 'unknown or duplicate group')
        seen.add(name)
        require(math.isfinite(weight) and weight >= 0, 'invalid weight')
        require(weight == 0 or name in deform, 'positive nondeform')
        require(allow_overflow or weight <= 1, 'overflow')
        if weight > 0:
            positive.append((name, weight))
    require(bool(positive), 'unbound vertex')
    return sorted(positive)


def normalize(row, max_sum_error=None):
    total = math.fsum(w for _, w in row)
    require(math.isfinite(total) and total > 0, 'invalid sum')
    if max_sum_error is not None:
        require(abs(total-1) <= max_sum_error, 'reference sum')
    out = tuple((n, w/total) for n, w in row)
    require(all(0 < w <= 1 for _, w in out), 'normalized range')
    require(abs(math.fsum(w for _,w in out)-1) <= 1e-12, 'normalized sum')
    return out


def plan(raw_rows, reference_rows, names, deform, custom_endpoints,
         reference_endpoints, expected_count=13380):
    """Return normalized candidate rows plus aggregate evidence; never mutate input.
    Endpoint values are (head,tail) in the same meter/world coordinate system.
    Reference rows indexed in exact same sorted body order as raw_rows.
    Only the observed six sole-positive distal overflow rows are eligible.
    """
    require(len(raw_rows)==len(reference_rows)==expected_count, 'inventory')
    maps = {}
    for side in ('L','R'):
        maps[side] = {f'finger2-{i}.{side}':f'finger.2.{i}.{side}' for i in range(1,4)}
        for src,dst in maps[side].items():
            require(dst in deform and src in reference_endpoints and dst in custom_endpoints, 'mapping absent')
            a,b=reference_endpoints[src],custom_endpoints[dst]
            require(len(a)==len(b)==2 and all(len(p)==3 for p in (*a,*b)), 'endpoint shape')
            require(all(math.isfinite(x) for p in (*a,*b) for x in p), 'endpoint nonfinite')
            require(max(math.dist(x,y) for x,y in zip(a,b)) <= 1e-6, 'endpoint mismatch')
    out=[]; repaired=[]; counts=Counter(); delta=[]
    for idx,raw in enumerate(raw_rows):
        pos=validate_row(raw,names,deform,allow_overflow=True)
        over=[(n,w) for n,w in pos if w>1]
        if not over:
            out.append(normalize(pos)); continue
        require(len(pos)==len(over)==1, 'overflow not sole influence')
        n,w=over[0]
        side=next((s for s in ('L','R') if n==f'finger.2.3.{s}'),None)
        require(side is not None, 'out-of-scope bone')
        # Bounds are exact observed diagnostic envelope, not a clipping tolerance.
        require(1.0000381469726562<=w<=1.000532627105713, 'unexpected overflow magnitude')
        mp=maps[side]
        ref=validate_row(reference_rows[idx],set(mp),set(mp))
        require(any(k==f'finger2-3.{side}' for k,_ in ref),'missing distal support')
        norm=normalize(ref,.00025)
        replacement=tuple(sorted((mp[k],value) for k,value in norm))
        out.append(replacement); repaired.append(idx); counts[side]+=1
        delta.append(1-dict(replacement)[n])
    require(counts==Counter({'L':3,'R':3}), 'unexpected repair count')
    repaired_set=set(repaired)
    require(all(out[i]==normalize(validate_row(raw_rows[i],names,deform)) for i in range(len(out)) if i not in repaired_set),'unaffected row mismatch')
    return tuple(out),tuple(repaired),dict(repaired=len(repaired),left=counts['L'],right=counts['R'],max_distal_weight_change=max(delta),max_sum_error=max(abs(math.fsum(w for _,w in row)-1) for row in out))


def verify_readback(planned, observed, tolerance=1e-6):
    """Exact group membership; tolerate only native storage quantization."""
    require(len(planned)==len(observed),'readback inventory')
    worst=0.0
    for a,b in zip(planned,observed):
        b=sorted(b)
        require([n for n,w in a]==[n for n,w in b],'readback membership')
        require(all(math.isfinite(w) and 0<w<=1 for n,w in b),'readback range')
        require(abs(math.fsum(w for n,w in b)-1)<tolerance,'readback sum')
        worst=max(worst,max(abs(x[1]-y[1]) for x,y in zip(a,b)))
    require(worst<tolerance,'readback weight mismatch')
    return worst
