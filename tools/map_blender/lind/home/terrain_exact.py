"""Exact planar earthworks integration over clipped terrain triangles (read-only).
Requires numpy and shapely. Input triangles are in local X east, Y north, Z up.
A positive projected overlap or uncovered area blocks volume calculation.
Vertical faces are reported but have zero projected area. No collision/G4 inference.
"""
import math
import numpy as np
from shapely.geometry import Polygon, box
from shapely.ops import unary_union


def clip_height(poly, level, keep_above):
    """Sutherland-Hodgman clipping against horizontal height plane."""
    out = []
    for a,b in zip(poly, poly[1:]+poly[:1]):
        da,db = a[2]-level,b[2]-level
        ia,ib = (da>=0,db>=0) if keep_above else (da<=0,db<=0)
        if ia: out.append(a)
        if ia != ib:
            t=da/(da-db)
            out.append(tuple(a[k]+t*(b[k]-a[k]) for k in range(3)))
    return out


def integrate(poly, level=0):
    """Signed integral of z-level on a convex polygon triangulated as a fan."""
    if len(poly)<3: return 0.0
    a=poly[0];total=0.0
    for b,c in zip(poly[1:],poly[2:]):
        area=abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2
        total+=area*((a[2]+b[2]+c[2])/3-level)
    return total


def exact_survey(meshes,bounds,area_tolerance=1e-7):
    if len(bounds)!=4 or not all(map(math.isfinite,bounds)) or bounds[2]<=bounds[0] or bounds[3]<=bounds[1]:
        raise ValueError('invalid bounds')
    if not math.isfinite(area_tolerance) or area_tolerance<0: raise ValueError('invalid tolerance')
    zone=box(*bounds); pieces=[]; polys=[]; vertical=0
    for name,triangles in meshes.items():
        t=np.asarray(triangles,dtype=float)
        if t.ndim!=3 or t.shape[1:]!=(3,3) or not np.isfinite(t).all(): raise ValueError('invalid triangles: '+name)
        lo=t[:,:,:2].min(axis=1); hi=t[:,:,:2].max(axis=1)
        mask=(hi[:,0]>=bounds[0])&(lo[:,0]<=bounds[2])&(hi[:,1]>=bounds[1])&(lo[:,1]<=bounds[3])
        for a,b,c in t[mask]:
            u=b-a;v=c-a;det=u[0]*v[1]-u[1]*v[0]
            if abs(det)<=1e-12:
                vertical+=1;continue
            inter=Polygon([a[:2],b[:2],c[:2]]).intersection(zone)
            if inter.is_empty or inter.area==0: continue
            if inter.geom_type!='Polygon' or inter.interiors: raise ValueError('unexpected clipped geometry')
            def height(x,y):
                s=((x-a[0])*v[1]-(y-a[1])*v[0])/det
                r=(u[0]*(y-a[1])-u[1]*(x-a[0]))/det
                return float(a[2]+s*u[2]+r*v[2])
            poly=[(x,y,height(x,y)) for x,y in list(inter.exterior.coords)[:-1]]
            pieces.append(poly);polys.append(inter)
    union=unary_union(polys);area=sum(p.area for p in polys)
    missing=max(0.0,zone.area-union.area);overlap=max(0.0,area-union.area)
    result=dict(zone_area_BU2=zone.area,covered_area_BU2=union.area,uncovered_area_BU2=missing,
                multiplicity_excess_area_BU2=overlap,clipped_faces=len(polys),vertical_projection_candidates=vertical,
                area_tolerance_BU2=area_tolerance,volume_eligible=missing<=area_tolerance and overlap<=area_tolerance and bool(polys))
    if result['volume_eligible']:
        level=sum(integrate(p) for p in pieces)/area
        cut=sum(integrate(clip_height(p,level,True),level) for p in pieces)
        fill=-sum(integrate(clip_height(p,level,False),level) for p in pieces)
        result.update(level_BU=level,cut_BU3=cut,fill_BU3=fill,imbalance_BU3=cut-fill,
                      min_BU=min(v[2] for p in pieces for v in p),max_BU=max(v[2] for p in pieces for v in p))
    return result
