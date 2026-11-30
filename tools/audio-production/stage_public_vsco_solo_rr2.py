"""Acquire second takes of exact public CC0 solo violin spiccato; no TWO inputs or secrets."""
import hashlib, json, pathlib, subprocess, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from stage_public_vsco_cello import REV, ROOT, META, CREDIT, verify, blob
PINS={"C3_v1_rr2":"7296148d638da5a13dc7869e4c698447b0754f27","C3_v2_rr2":"604935c00648d3cf3de3812d058116a2fea2e2b9","E3_v1_rr2":"e6fb2b1addc8baf3136fcb76b43e8f554da64020","E3_v2_rr2":"77290d529a4f0d9618df5edeaed1fd33a08cee99","G3_v1_rr2":"51e5e0a2c564d4b2ff1ad9bcb04e33b23d610806","G3_v2_rr2":"46a505b3aaf448ae9849d015f84daeabffc02da4","A3_v1_rr2":"62e4007089ee95bc0bb6d7564b25d7db5bde43f3","A3_v2_rr2":"decce7ea868ddf499e2e611f9814f0865cdf7a2a","C4_v1_rr2":"c4a85464d54132ebd749a4478e0eb0aebb105434","C4_v2_rr2":"7a236b75693dcf3334b0cbe315492b478a14a8d6","E4_v1_rr2":"9958739b6962455e04cd091ed5f2c5abcf5a14dc","E4_v2_rr2":"b603d34101e30c725aaa4d13086c8e5fbee053cb"}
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
