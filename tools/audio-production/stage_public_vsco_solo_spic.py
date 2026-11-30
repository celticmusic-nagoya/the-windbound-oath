"""Acquire exact public CC0 solo violin spiccato; no TWO inputs or secrets."""
import hashlib, json, pathlib, subprocess, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from stage_public_vsco_cello import REV, ROOT, META, CREDIT, verify, blob
PINS={"C3_v1_rr1":"c9abfda176f7c980a813cab215d8c7d9a7202702","C3_v2_rr1":"2db2c5caa332b7f80ce3db072751ffb261e02507","E3_v1_rr1":"8fa7ec4ed3489504ed74b6d93d5ae9d0f5ddb81c","E3_v2_rr1":"9b62458ed0cf1d75d3f8b9c81d0a2bdb306ceee1","G3_v1_rr1":"cbd6597be4125472c37149341bba7864adb6c2bc","G3_v2_rr1":"48c6b41928f6b676c4b3372ef3bf7e271370566f","A3_v1_rr1":"908f547bf41f4c96f563a477d49729837512a21e","A3_v2_rr1":"1dea32d696864337efef8d8c6b0cd28adf1161d5","C4_v1_rr1":"e28743348f83c23fbacba710f2d0ca1efe1732be","C4_v2_rr1":"9ba721d1e32ea23a21668fb93a20b8c7baba8552","E4_v1_rr1":"253fda64fb563265822d6b4ba01aa3611e77607f","E4_v2_rr1":"92f3ec662cf22a853c7742fc75a003239915eebc"}
MAX_FILE=1_000_000
def get(item):
    name,h=item
    filename='LLVln_spic_'+name+'.wav'
    path='Strings/Solo Violin/spic/'+filename
    with urllib.request.urlopen(ROOT+urllib.parse.quote(path), timeout=40) as f:
        b=f.read(MAX_FILE+1)
    if not 44<=len(b)<=MAX_FILE or blob(b)!=h: raise ValueError('size or identity mismatch')
    if b[:4]!=b'RIFF' or b[8:12]!=b'WAVE': raise ValueError('not WAV')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i','pipe:0','-f','null','-'],input=b,check=True)
    return 'spic/'+filename,b
def stage(out):
    if out.exists(): raise FileExistsError(out)
    files={}
    for name,(h,n) in META.items():
        with urllib.request.urlopen(ROOT+urllib.parse.quote(name),timeout=40) as f:
            files[name]=verify(f.read(n+1),h,n)
    if b'CC0 1.0 Universal' not in files['LICENSE'] or b'ANY purpose' not in files['Readme.txt']: raise ValueError('license mismatch')
    with ThreadPoolExecutor(max_workers=4) as pool: files.update(pool.map(get,PINS.items()))
    files['ATTRIBUTION.txt']=(CREDIT+'\n').encode()
    files['pins.json']=(json.dumps(PINS,indent=2)+'\n').encode()
    receipt=dict(revision=REV,license='CC0-1.0',source=ROOT,files={n:dict(size=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha=blob(b)) for n,b in files.items()})
    out.mkdir(parents=True,exist_ok=False)
    for n,b in files.items():
        p=out/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    (out/'transport.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt))
if __name__=='__main__': stage(pathlib.Path(sys.argv[1]))
