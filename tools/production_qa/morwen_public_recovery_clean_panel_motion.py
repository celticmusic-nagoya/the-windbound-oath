"""Read-only panel-motion diagnostic; no GUI input or edit authority.
Two or more uniquely recognized right-panel anchors must move coherently.
Identical label sets do not prove that the panel was stationary.
"""
import hashlib
import json
import math
import re
import statistics
import struct
import subprocess
import sys
from pathlib import Path
from morwen_public_recovery_clean_panel_nav import LABELS, normalized

def positions(data, expected_sha):
    if data.get('screen_px') != [1024, 768] or data.get('screenshot_sha256') != expected_sha:
        raise ValueError('unbound observation')
    matches=data.get('matches')
    if not isinstance(matches,list) or len(matches)>512:
        raise ValueError('invalid observation count')
    out={}
    for row in matches:
        if not isinstance(row,dict) or not isinstance(row.get('label'),str):
            raise ValueError('invalid observation')
        x,y,w,h=(row.get(k) for k in ('x','y','w','h'))
        if not all(type(v) in (int,float) and math.isfinite(v) for v in (x,y,w,h)):
            raise ValueError('invalid coordinates')
        if not (0<w<=1024 and 0<h<=768 and 0<=x-w/2<=x+w/2<=1024 and 0<=y-h/2<=y+h/2<=768):
            raise ValueError('invalid bounds')
        if x-w/2<614 or x>=950 or not 120<y<750:
            continue
        text=normalized(row['label'])
        for label in LABELS:
            key=normalized(label)
            if text==key or re.fullmatch(re.escape(key)+r'(?:\s*:\s*|\s+)[+-]?\d+(?:\.\d+)?(?:\s*cm)?',text):
                out.setdefault(label,[]).append((x,y))
    return {k:v[0] for k,v in out.items() if len(v)==1}

def classify(a,b):
    shared=sorted(a.keys() & b.keys())
    if len(shared)<2:
        return 'PANEL_INSUFFICIENT_ANCHORS'
    if any(abs(b[k][0]-a[k][0])>6 for k in shared):
        return 'PANEL_INCONSISTENT_MOTION'
    dy=[b[k][1]-a[k][1] for k in shared]
    center=statistics.median(dy)
    if max(abs(v-center) for v in dy)>6:
        return 'PANEL_INCONSISTENT_MOTION'
    if all(abs(v)<=3 for v in dy):
        return 'PANEL_ANCHORS_STATIONARY'
    if all(v<=-12 for v in dy):
        return 'PANEL_ANCHORS_MOVED_UP'
    if all(v>=12 for v in dy):
        return 'PANEL_ANCHORS_MOVED_DOWN'
    return 'PANEL_MOTION_UNCERTAIN'

def observe(tool,path):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or not 24<=path.stat().st_size<=8*1024*1024:
        raise ValueError('invalid image')
    raw=path.read_bytes()
    if raw[:8]!=b'\x89PNG\r\n\x1a\n' or raw[12:16]!=b'IHDR' or struct.unpack('>II',raw[16:24])!=(1024,768):
        raise ValueError('invalid image dimensions')
    sha=hashlib.sha256(raw).hexdigest()
    p=subprocess.run([str(tool),'--panel-anchors',str(path)],capture_output=True,timeout=40)
    if p.returncode!=0:
        raise ValueError('observation failed')
    if not 0<len(p.stdout)<=128*1024:
        raise ValueError('output size')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
        raise ValueError('image changed')
    return positions(json.loads(p.stdout),sha)

if __name__=='__main__':
    try:
        if len(sys.argv)!=4:
            raise ValueError('usage')
        print(classify(observe(sys.argv[1],sys.argv[2]),observe(sys.argv[1],sys.argv[3])))
    except ValueError as exc:
        codes={'unbound observation':'BINDING','invalid observation count':'COUNT','invalid observation':'ROW',
               'invalid coordinates':'COORDINATES','invalid bounds':'BOUNDS','invalid image':'IMAGE',
               'invalid image dimensions':'DIMENSIONS','observation failed':'PROCESS','output size':'OUTPUT','image changed':'CHANGED','usage':'ARGS'}
        print('PANEL_OBSERVATION_INVALID_'+codes.get(str(exc),'VALUE'),file=sys.stderr)
        sys.exit(2)
    except Exception:
        print('PANEL_OBSERVATION_INVALID_RUNTIME',file=sys.stderr)
        sys.exit(2)
