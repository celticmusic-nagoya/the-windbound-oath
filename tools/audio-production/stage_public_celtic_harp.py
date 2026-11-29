"""Acquire only public CC BY 4.0 Celtic harp samples, no TWO data."""
import hashlib, json, pathlib, subprocess, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
REV='a18f700deccdeb2af270c47d822084285e41099b'
ROOT='https://raw.githubusercontent.com/floe-audio/Harp/'+REV+'/'
META={'readme.md':('b5b24c97e9dbbb863d8d0945ed92b4d89e067555',1390),'library/license.txt':('da6ab6cc8f333d7e89a99812866df8f24374d47c',18657),'library/Lua/sample_info.lua':('cd0cfc032e38b5f93cea4256227b2e717d4cf6a1',18867)}
SAMPLES=[
('D2',50,'aa220747538099fca83c336d1ba293bf77eac030',389209),
('G2',55,'a836ae81b3f4f6b89ed9f725d0c50b78a864ea1c',401222),
('A2',57,'d8aedb029383b1aac7c3c2dfe42e57abe808e65d',411384),
('A#2',58,'cca838b3b6dea6926871c9a393fbf0a877e0fe0c',375973),
('C3',60,'8ca1eb613e6551af0c6565a8e0acf5c6db870ab2',456839),
('D3',62,'620e7d042996756f262120e27b65e23d39c34d8e',347704),
('E3',64,'6ec4a280a5913f8b8aaa8ab13efe1e7d262ec6d7',392960),
('F3',65,'6b79427c336b00b815bfd348e01c28f58d9716b2',598874),
('G3',67,'d0ce5c47dc8dddbe5d7022099704763c42093ca3',250546),
('A3',69,'286634fa8e90f98785fd3f78a74de6e50d7b56c7',676938),
('A#3',70,'50efb250f63c879a5131cfd3cd3d5f158154d1e8',242008),
('C4',72,'d9a48358da616a1ebe7bc64a79f3236c8841fa35',249651),
('D4',74,'5f86c735aa57d359f926cb7ba505b189e1f424f6',309955),
('E4',76,'2af9e4c89123864941278b6df4bfa1e15f9f63f0',235062),
('F4',77,'01df354355d95152485f3e5969d96dc57c06cc4a',171909),
('G4',79,'262d426034d8318a9f69744c03020c16c3060a1f',130780),
('A4',81,'95d1f3ad5a8e9547d5a14d631e96cda1426a03b1',218824)]
CREDIT='Etherealwinds Harp 2: Community Edition by Versilian Studios; Floe team FLAC conversion and retuning. https://github.com/floe-audio/Harp ; https://versilian-studios.com/etherealwinds-harp/ ; CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ . Unmodified acquisition copy; no endorsement implied.'
def sha(b):return hashlib.sha256(b).hexdigest()
def verify(b,h,n):
    if len(b)!=n or n>1_000_000 or hashlib.sha1(('blob %d\0'%len(b)).encode()+b).hexdigest()!=h:raise ValueError('source identity mismatch')
    return b
def fetch(p,h,n):
    with urllib.request.urlopen(ROOT+urllib.parse.quote(p),timeout=30) as f:b=f.read(n+1)
    return verify(b,h,n)
def stage(out):
    if out.exists():raise FileExistsError(out)
    files={p:fetch(p,*v) for p,v in META.items()}
    if b'Attribution 4.0 International' not in files['library/license.txt'] or b'Celtic harp' not in files['readme.md']:raise ValueError('license mismatch')
    def get(row):
        label,root,h,n=row;name='EWHarp_Normal_'+label+'_v2_RR1.flac';data=fetch('library/Samples/Harp/'+name,h,n)
        if not data.startswith(b'fLaC'):raise ValueError('not FLAC')
        subprocess.run(['ffmpeg','-v','error','-xerror','-i','pipe:0','-f','null','-'],input=data,check=True)
        return name,data
    with ThreadPoolExecutor(max_workers=4) as pool:files.update(pool.map(get,SAMPLES))
    if len(files)!=20 or sum(map(len,files.values()))>6_000_000:raise ValueError('bounds')
    files['ATTRIBUTION.txt']=(CREDIT+'\n').encode()
    receipt=dict(revision=REV,license='CC-BY-4.0',source=ROOT,files={n:dict(size=len(b),sha256=sha(b)) for n,b in files.items()})
    out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():p=out/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    (out/'transport.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt))
if __name__=='__main__':stage(pathlib.Path(sys.argv[1]))
