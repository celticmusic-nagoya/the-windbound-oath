"""Exact upstream CC0 release recordings; no project audio."""
import sys, pathlib, json, hashlib, subprocess
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'audio-production'))
from probe_button_accordion import REV,ROOT,fetch,git_hash
from stage_public_cc0 import META
PINS={"A5":["27efb34f0a6c321d6480fea44998f9100434792c",39202],"B5":["839dbbc44625b139019d334758e9635c72730d6b",48230],"C6":["839dbbc44625b139019d334758e9635c72730d6b",48230],"D5":["fc391d5aae45154dc22afbc5b8229709430395e4",43802],"D6":["4e9a79d5d3650f6da1c015532f81bae7e7899220",30682],"E5":["73b54857ccb57a4558e1387e7f2a3f7ab27420b4",35509],"F#5":["fd9d141ae1c1df9a7ba94091fc62f894b4d97bb6",38995],"G5":["dbf219f73a4014ede45ed8c2f64f346e5631c03b",37925]}
def main(out):
    out.mkdir(parents=True,exist_ok=False)
    files={n:fetch(n,h) for n,h in META}
    assert b'CC0 1.0 Universal' in files['LICENSE.txt'] and b'CC0' in files['README.txt']
    for label,(h,size) in PINS.items():
        n=f'rel/Button Accordion HN {label}_rel.flac'
        b=fetch(n,h);assert len(b)==size and b.startswith(b'fLaC')
        subprocess.run(['ffmpeg','-v','error','-xerror','-i','pipe:0','-f','null','-'],input=b,check=True)
        files[n]=b
    receipt=dict(revision=REV,source=ROOT,license='CC0-1.0',scope='public upstream release subset only',files={n:dict(sha256=hashlib.sha256(b).hexdigest(),size=len(b),git_blob_sha=git_hash(b)) for n,b in files.items()})
    for n,b in files.items():
        p=out/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    (out/'transport.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt))
if __name__=='__main__':main(pathlib.Path(sys.argv[1]))
