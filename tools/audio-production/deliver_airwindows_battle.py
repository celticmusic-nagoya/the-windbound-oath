"""C41 private actual-battle gate: verify recovered C35 stems, invoke C40, then encode/QA.
Run locally only; no upload, no publication, no overwrite. Selftest is dependency-free.
"""
import argparse
import hashlib
import json
import math
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

FS=48000
FRAMES=768000
MASTER_SHA="5be94876cad16f11b439a6a80b6180fdae9de58c73936b67ac2e0bc27ab03118"
ROLES=("lead","short_bows","cello","bodhran")
MAX_BYTES=8*1024*1024
# C35 reconstruction residual was 6.86e-8 before PCM quantization.
# Allow 24-bit rounding only, not a lossy source or fader changes.
RMS_LIMIT=1e-6
PEAK_LIMIT=4e-6
SEAM_LIMIT=.004

def require(ok,msg):
    if not ok: raise ValueError(msg)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def checked(p,digest,frames):
    require(p.is_file() and not p.is_symlink() and p.stat().st_size<=MAX_BYTES,"invalid WAV")
    require(re.fullmatch("[0-9a-f]{64}",digest or "") is not None and sha(p)==digest,"SHA mismatch")
    with wave.open(str(p),"rb") as f:
        require(f.getnchannels()==2 and f.getframerate()==FS and f.getnframes()==frames and f.getsampwidth()==3 and f.getcomptype()=="NONE","expected aligned stereo PCM24")
    return p

def samples(b):
    return (int.from_bytes(b[i:i+3],"little",signed=True) for i in range(0,len(b),3))

def compare(master,stems,frames):
    from contextlib import ExitStack
    with ExitStack() as stack:
        streams=[stack.enter_context(wave.open(str(p),"rb")) for p in [master,*stems]]
        energy=0; worst=0; count=0
        for start in range(0,frames,4096):
            n=min(4096,frames-start)
            raw=[s.readframes(n) for s in streams]
            require(all(len(b)==n*6 for b in raw),"truncated PCM")
            for a,*rest in zip(*(samples(b) for b in raw)):
                delta=a-sum(rest)
                energy+=delta*delta
                worst=max(worst,abs(delta));count+=1
        require(count==frames*2,"frame count mismatch")
    rms=math.sqrt(energy/count)/8388608;peak=worst/8388608
    require(rms<=RMS_LIMIT and peak<=PEAK_LIMIT,"recovered stems do not reconstruct original master")
    return {"residual_rms":rms,"residual_peak":peak,"frames":frames}

def resolve(root,name):
    require(isinstance(name,str) and name,"missing source file")
    p=root/name
    require(not p.is_symlink(),"symlink source")
    p=p.resolve()
    require(p.is_relative_to(root),"source outside manifest directory")
    return p

def recover(manifest,master,frames,master_sha):
    root=manifest.resolve().parent
    j=json.loads(manifest.read_text(encoding="utf-8"))
    require(j["sample_rate"]==FS and j["loop"] is True and set(j["stems"])==set(ROLES),"wrong C35 manifest")
    master=checked(master,master_sha,frames)
    paths=[checked(resolve(root,j["stems"][k]["file"]),j["stems"][k]["sha256"],frames) for k in ROLES]
    require(len(set(paths+[master.resolve()]))==5,"duplicate source")
    result=compare(master,paths,frames)
    require(sha(master)==master_sha and all(sha(p)==j["stems"][k]["sha256"] for k,p in zip(ROLES,paths)),"source changed")
    return result

def seam(p):
    with wave.open(str(p),"rb") as f:
        n=f.getnframes();w=f.getsampwidth()
        require(n>=4 and f.getnchannels()==2 and w in (2,3),"invalid seam input")
        a=f.readframes(2);f.setpos(n-2);b=f.readframes(2)
    first=[int.from_bytes(a[i:i+w],"little",signed=True) for i in range(0,len(a),w)]
    last=[int.from_bytes(b[i:i+w],"little",signed=True) for i in range(0,len(b),w)]
    scale=2**(8*w-1)
    return {"jump":max(abs(first[i]-last[i+2]) for i in range(2))/scale,
            "slope_delta":max(abs((first[i+2]-first[i])-(last[i+2]-last[i])) for i in range(2))/scale}

def run(manifest,master,archive,out):
    require(not out.exists() and not out.is_symlink(),"new output directory required")
    receipt=recover(manifest,master,FRAMES,MASTER_SHA)
    ffmpeg=shutil.which("ffmpeg")
    require(ffmpeg is not None,"FFmpeg unavailable")
    import export_delivery
    import mix_airwindows_stems as mixer
    # Real source gates execute before VST3 or writes.
    out.mkdir(parents=True,exist_ok=False)
    mixed=out/"mix"
    mixer.local(manifest,archive,mixed)
    q=json.loads((mixed/"qualification.json").read_text())
    require(q["status"]=="PASS" and not q["synthetic_only"] and q["frames"]==FRAMES,"not actual C35 result")
    wav24=mixed/"candidate.wav"
    require(sha(wav24)==q["sha256"]["candidate.wav"],"candidate changed")
    s=seam(wav24)
    require(s["jump"]<=SEAM_LIMIT and s["slope_delta"]<=SEAM_LIMIT,"actual master loop HOLD")
    # Existing exporter accepts PCM16; retain the 24-bit original untouched.
    wav16=out/"delivery-input.wav"
    common=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-n"]
    subprocess.run(common+["-i",str(wav24),"-map","0:a:0","-c:a","pcm_s16le",str(wav16)],check=True,timeout=90)
    d=export_delivery.export(wav16,sha(wav16),out/"delivery","loop",ffmpeg)
    require(d["formats"]["opus"]["status"]=="PASS","Opus technical HOLD")
    with tempfile.TemporaryDirectory() as td:
        decoded=pathlib.Path(td)/"decoded.wav"
        subprocess.run(common+["-i",str(out/"delivery/delivery.ogg"),"-c:a","pcm_s16le",str(decoded)],check=True,timeout=90)
        with wave.open(str(decoded),"rb") as f:
            require(f.getnframes()==FRAMES and f.getnchannels()==2 and f.getframerate()==FS,"decoded loop shape")
        ds=seam(decoded)
        require(ds["jump"]<=SEAM_LIMIT and ds["slope_delta"]<=SEAM_LIMIT,"decoded musical seam HOLD")
    require(sha(master)==MASTER_SHA and sha(wav24)==q["sha256"]["candidate.wav"],"source or candidate changed")
    report={"status":"TECHNICAL_PASS","candidate_only":True,"source_sha256":MASTER_SHA,
            "reconstruction":receipt,"master_seam":s,"decoded_seam":ds,"mix":q,
            "delivery_opus":d["formats"]["opus"],"pitch":"NOT_RUN","listening":"NOT_RUN","adoption":"NOT_REQUESTED"}
    (out/"battle-delivery.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))

def selftest():
    with tempfile.TemporaryDirectory() as t:
        root=pathlib.Path(t);n=64
        def write(p,v):
            with wave.open(str(p),"wb") as f:
                f.setnchannels(2);f.setsampwidth(3);f.setframerate(FS)
                f.writeframes(int(v).to_bytes(3,"little",signed=True)*(2*n))
        master=root/"master.wav";write(master,1000)
        stems={}
        for k in ROLES:
            p=root/(k+".wav");write(p,250);stems[k]={"file":p.name,"sha256":sha(p)}
        j={"sample_rate":FS,"loop":True,"stems":stems};m=root/"manifest.json";m.write_text(json.dumps(j))
        assert recover(m,master,n,sha(master))["residual_rms"]==0
        assert seam(master)=={"jump":0,"slope_delta":0}
        def reject(fn):
            try:fn()
            except ValueError:return
            raise AssertionError("invalid source accepted")
        reject(lambda:recover(m,master,n,"0"*64))
        p=root/"lead.wav";write(p,500)
        reject(lambda:recover(m,master,n,sha(master)))
        stems["lead"]["sha256"]=sha(p);m.write_text(json.dumps(j))
        reject(lambda:recover(m,master,n,sha(master)))
    print("C41 recovery gate: exact reconstruction, wrong master SHA, wrong stem SHA, incorrect stem sum, seam PASS")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="mode",required=True);s.add_parser("selftest")
    a=s.add_parser("run")
    for name in ("manifest","master","archive","out"):a.add_argument(name,type=pathlib.Path)
    args=p.parse_args()
    if args.mode=="selftest":selftest()
    else:run(args.manifest,args.master,args.archive,args.out)
