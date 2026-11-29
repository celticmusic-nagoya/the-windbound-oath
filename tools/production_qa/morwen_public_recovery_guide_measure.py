"""W139: measure the verified prior native guide images, not scalp geometry.
No GUI action, model edit, or public evidence output.
"""
import io
import json
import os
import sys
import zipfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import morwen_public_recovery as r
import morwen_public_recovery_successor as s
import morwen_public_recovery_verified_trial as v
import morwen_w128_guide as g

def bounds(mask):
    y, x = np.nonzero(mask)
    return [int(x.min()), int(y.min()), int(x.max()), int(y.max())] if len(x) else None

def inspect(raw, name):
    im = Image.open(io.BytesIO(raw)).convert('RGB')
    r.require(im.size == g.SCREEN)
    a = np.asarray(im, dtype=np.int16)
    wire = g.guide_mask(a)
    x0,y0,x1,y1 = g.VIEW
    # W129 hair-color predicate is a visible color proxy, not a scalp mask.
    red,green,blue = a[:,:,0],a[:,:,1],a[:,:,2]
    hair = (red-green>=20)&(blue-green>=20)&(np.abs(red-blue)<=20)&(red<170)
    roi = np.zeros_like(hair)
    roi[y0:y1,x0:x1] = True
    hair &= roi
    hair &= ~wire
    guide = '-g2-view-' in name
    info = dict(view=name, sha256=r.sha(raw), screen_px=list(im.size),
                hair_color_proxy_bounds_px=bounds(hair), hair_color_proxy_count=int(hair.sum()),
                wire_count=int(wire.sum()), wire_bounds_px=bounds(wire), handles=[],
                confidence='VISIBLE_COLOR_PROXY_ONLY')
    draw = ImageDraw.Draw(im)
    if guide and 250 <= int(wire.sum()) <= 45000:
        pts = g.control_points(a)
        info['handles'] = [dict(x=round(float(x),3),y=round(float(y),3),area=int(n),green_ring=int(k)) for x,y,n,k in pts]
        info['confidence'] = 'GUIDE_SCREEN_OBSERVATION' if len(pts)>=3 else 'HOLD_HANDLE_DETECTION'
        for i,(x,y,n,k) in enumerate(pts):
            draw.ellipse((x-4,y-4,x+4,y+4),outline='#ff4040',width=2)
            draw.text((x+5,y-5),str(i+1),fill='#ff4040')
    elif guide:
        info['confidence']='HOLD_WIRE_DETECTION'
    if info['wire_bounds_px'] and guide:
        draw.rectangle(info['wire_bounds_px'],outline='#e6c44c',width=2)
    if info['hair_color_proxy_bounds_px']:
        draw.rectangle(info['hair_color_proxy_bounds_px'],outline='#48b8ff',width=2)
    buf = io.BytesIO()
    im.save(buf,format='PNG')
    return info,buf.getvalue()

def measure(root, env):
    pin_raw=(root/'pin.json').read_bytes()
    r.require(s.ft.git_sha(pin_raw)==s.PIN_BLOB)
    pin=v.unique_json(pin_raw)
    raw=(root/'source.zip').read_bytes()
    native=v.verify(raw,pin)
    staged=Path(env['RUNNER_TEMP'])/'Morwen-resume.vroid'
    r.require(staged.is_file() and not staged.is_symlink() and staged.read_bytes()==native)
    out={}
    rows=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for name in s.VIEWS:
            info,marked=inspect(z.read(name),name)
            rows.append(info)
            out['measured-'+name]=marked
    # View labels are observed source labels; no fabricated camera extrinsics or point correspondence.
    guide_rows=[x for x in rows if '-g2-view-' in x['view']]
    out['guide-measurements.json']=json.dumps(dict(
        schema='morwen_w139_native_guide_screen_observations_v1',
        status='OBSERVED_2D_NOT_D4_NOT_NATIVE_3D',
        source_native_sha256=pin['native_sha256'],source_archive_sha256=pin['archive_sha256'],
        source_run_id=pin['run_id'],observation_run_id=env['GITHUB_RUN_ID'],
        origin='prior W133b views, verified archive; not fresh capture',
        guide_views_with_detected_handles=sum(x['confidence']=='GUIDE_SCREEN_OBSERVATION' for x in guide_rows),
        rows=rows,scalp_xyz=None,view_correspondence=None,
        limitations='color masks and screen coordinates only; camera registration, hidden scalp and native geometry unknown',
        D4='NOT_RUN',G2='HOLD'),sort_keys=True,indent=2).encode()
    out['SHA256SUMS.json']=json.dumps({k:r.sha(x) for k,x in out.items()},sort_keys=True).encode()
    return out

def preserve(api, env, root):
    r.stage('GUIDE_MEASUREMENT_FENCE');s.fence(api,env,root)
    r.stage('GUIDE_MEASUREMENT_OBSERVE');members=measure(root,env)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as z:
        for name,raw in members.items():
            info=zipfile.ZipInfo(name);info.external_attr=0o100600<<16;z.writestr(info,raw)
    raw=buf.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        r.verify_inventory(z);r.require(all(z.read(k)==x for k,x in members.items()))
    s.fence(api,env,root)
    r.publish_private(api,env,raw,'recovery')
    print('GUIDE_SCREEN_MEASUREMENTS_PRESERVED_NOT_D4',flush=True)

if __name__=='__main__':
    try:
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'private-preservation'))
        from release_transport import request
        env=os.environ.copy();root=Path(env['RUNNER_TEMP'])/'morwen-private-recovery'
        r.require(root.is_dir() and not root.is_symlink() and root.stat().st_mode&0o077==0)
        preserve(request,env,root)
    except Exception:
        print('GUIDE_MEASUREMENT_BLOCKED',flush=True)
        raise SystemExit(1) from None
