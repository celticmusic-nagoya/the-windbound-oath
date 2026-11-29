"""Bounded acquisition of public CC0 recordings; no TWO input or credential."""
import hashlib, json, pathlib, subprocess, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from stage_public_vsco_cello import REV, ROOT, META, CREDIT, verify
MANIFEST=pathlib.Path(__file__).with_name('vsco_orchestra_manifest.txt')
def rows():
    data=[(g,p,h,int(n)) for g,p,h,n in (l.split('|') for l in MANIFEST.read_text().splitlines())]
    if len(data)!=31 or len({p for g,p,h,n in data})!=31 or sum(n for g,p,h,n in data)>45_000_000: raise ValueError('manifest bounds')
    if any(g not in ('strings','ostinato','flute','horn','drum') or not p.endswith('.wav') or '..' in pathlib.PurePosixPath(p).parts or n>3_000_000 for g,p,h,n in data): raise ValueError('invalid manifest')
    return data
def fetch(path,h,n):
    with urllib.request.urlopen(ROOT+urllib.parse.quote(path),timeout=40) as f: b=f.read(n+1)
    return verify(b,h,n)
def stage(out):
    if out.exists(): raise FileExistsError(out)
    files={n:fetch(n,*v) for n,v in META.items()}
    if b'CC0 1.0 Universal' not in files['LICENSE'] or b'ANY purpose' not in files['Readme.txt']: raise ValueError('license mismatch')
    def get(row):
        g,p,h,n=row;b=fetch(p,h,n)
        if b[:4]!=b'RIFF' or b[8:12]!=b'WAVE':raise ValueError('not WAV')
        subprocess.run(['ffmpeg','-v','error','-xerror','-i','pipe:0','-f','null','-'],input=b,check=True)
        return g+'/'+pathlib.PurePosixPath(p).name,b
    with ThreadPoolExecutor(max_workers=4) as pool:files.update(pool.map(get,rows()))
    files['ATTRIBUTION.txt']=(CREDIT+'\n').encode();files['vsco_orchestra_manifest.txt']=MANIFEST.read_bytes()
    receipt=dict(revision=REV,license='CC0-1.0',source=ROOT,files={n:dict(size=len(b),sha256=hashlib.sha256(b).hexdigest()) for n,b in files.items()})
    out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items(): p=out/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    (out/'transport.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt))
if __name__=='__main__': stage(pathlib.Path(sys.argv[1]))
