"""Compare C40, C43 and C45 on public CC0 recording excerpts.
Percussion fixture is VCSL frame drum, not bodhran; no project score or audio.
CI publishes metrics only.
"""
import json
import pathlib
import subprocess
import sys
import tempfile
import numpy as np
import mix_airwindows_stems as mixer
import probe_airwindows_vst3 as aw
import stage_public_vsco_cello as cello
import stage_public_vsco_solo_violin as violin
import stage_public_vsco_solo_spic as spic
import probe_frame_drum as frame
FS=mixer.FS
N=FS*6

def make(raw,amplitude,offset,repeat=False):
    b=subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i","pipe:0","-map","0:a:0",
                      "-ac","2","-ar",str(FS),"-t","4","-f","f32le","pipe:1"],input=raw,
                      capture_output=True,check=True,timeout=60).stdout
    mixer.require(len(b)%8==0 and 0<len(b)<=FS*4*8,"invalid excerpt")
    x=np.frombuffer(b,dtype="<f4").reshape(-1,2).T.copy()
    mixer.require(np.isfinite(x).all() and mixer.peak(x)>1e-4,"invalid source")
    if repeat:
        x=x[:,:min(x.shape[1],FS//2)]
    fade=min(240,x.shape[1]//4)
    mixer.require(fade>0,"short fixture")
    x[:,:fade]*=np.linspace(0,1,fade); x[:,-fade:]*=np.linspace(1,0,fade)
    x*=amplitude/mixer.peak(x)
    y=np.zeros((2,N),dtype=np.float32)
    for start in ([offset,offset+FS*2,offset+FS*4] if repeat else [offset]):
        n=min(x.shape[1],N-start)
        y[:,start:start+n]=x[:,:n]
    return y

def run(out):
    meta={n:cello.fetch(n,*v) for n,v in cello.META.items()}
    mixer.require(b"CC0 1.0 Universal" in meta["LICENSE"] and b"ANY purpose" in meta["Readme.txt"],"license mismatch")
    vname,vraw=violin.get(("A4_f",violin.PINS["A4_f"]))
    sname,sraw=spic.get(("C4_v1_rr1",spic.PINS["C4_v1_rr1"]))
    cname="susvib_D2_v1_1.wav";craw=cello.fetch(cello.BASE+cname,*cello.SAMPLES[cname])
    flic=frame.fetch("LICENSE","0e259d42c996742e9e3cba14c677129b2c1b6311",7048)
    fread=frame.fetch("README.md","655eaa2be2a415dfa526bf6e7729aa40590ac0e8",4365)
    mixer.require(b"CC0" in flic and b"CC0" in fread,"frame license mismatch")
    pname,h,n=frame.PINS["open"]
    praw=frame.fetch(frame.BASE+pname,h,n)
    sources={"lead":(vname,vraw,.12,FS//4,False),"short_bows":(sname,sraw,.08,FS//2,True),
             "cello":(cname,craw,.10,FS//8,False),"bodhran":(pname,praw,.07,FS//3,True)}
    stems={k:make(raw,amp,offset,repeat) for k,(_,raw,amp,offset,repeat) in sources.items()}
    release=json.loads(aw.fetch(aw.API,2*1024*1024));asset=aw.resolve(release)
    mixer.require(asset["id"]==aw.PINNED_ASSET and asset["digest"]=="sha256:"+aw.PINNED_SHA,"release changed")
    blob=aw.fetch(asset["browser_download_url"],aw.MAX_ARCHIVE)
    mixer.require(len(blob)==asset["size"] and mixer.sha(blob)==aw.PINNED_SHA,"archive SHA")
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as td:
        root=pathlib.Path(td);bundle,binary=aw.unpack_bundle(blob,root)
        mixer.require(mixer.sha(binary.read_bytes())==aw.PINNED_BINARY,"binary SHA")
        a=mixer.mix(bundle,stems,False,root/"legacy",False,"c40","public_cc0_fixture")
        b=mixer.mix(bundle,stems,False,root/"color",False,"c43-color","public_cc0_fixture")
        mixer.require(a["sha256"]["reference.wav"]==b["sha256"]["reference.wav"],"different comparison reference")
        for rec in b["stems"]:
            expected={"lead":["Tube2"],"short_bows":["TransDesk"],"cello":["Mojo"],"bodhran":["PurestDrive","Tape"]}[rec["role"]]
            mixer.require([e["name"] for e in rec["effects"]]==expected,"wrong profile routing")
        mixer.require(abs(a["candidate"]["lufs"]-b["candidate"]["lufs"])<=.30,"profile LUFS mismatch")
        mixer.require(a["sha256"]["candidate.wav"]!=b["sha256"]["candidate.wav"],"no profile difference")
        old=mixer.load_wav(root/"legacy/candidate.wav",a["sha256"]["candidate.wav"])
        new=mixer.load_wav(root/"color/candidate.wav",b["sha256"]["candidate.wav"])
        c=mixer.mix(bundle,stems,False,root/"frame",False,"c45-frame","public_cc0_fixture")
        mixer.require(c["sha256"]["reference.wav"]==a["sha256"]["reference.wav"],"different frame comparison reference")
        for oldrec,newrec in zip(b["stems"],c["stems"]):
            mixer.require(oldrec["role"]==newrec["role"],"role order")
            if newrec["role"]=="bodhran":
                mixer.require([e["name"] for e in newrec["effects"]]==["TransDesk"] and newrec["wet"]==.22,"frame routing")
                mixer.require(newrec["delta_relative_db"]<oldrec["delta_relative_db"],"frame waveform preservation regression")
            else:
                mixer.require([e["name"] for e in newrec["effects"]]==[e["name"] for e in oldrec["effects"]],"string routing changed")
                mixer.require(abs(newrec["delta_relative_db"]-oldrec["delta_relative_db"])<.1,"string response changed")
        mixer.require(abs(c["candidate"]["lufs"]-b["candidate"]["lufs"])<=.30,"frame LUFS mismatch")
        latest=mixer.load_wav(root/"frame/candidate.wav",c["sha256"]["candidate.wav"])
        mixer.require(c["sha256"]["candidate.wav"]!=b["sha256"]["candidate.wav"],"no frame difference")
        q={"status":"PASS","input_kind":"public_cc0_fixture","project_audio":"NOT_RUN","listening":"NOT_RUN",
           "source_revision":cello.REV,"attribution":cello.CREDIT,"license":"CC0-1.0",
           "sources":{k:{"file":v[0],"sha256":mixer.sha(v[1]),"git_blob":cello.blob(v[1])} for k,v in sources.items()},
           "percussion_note":"VCSL frame drum proxy, not actual bodhran",
           "frame_source_revision":frame.REV,"frame_license_sha256":mixer.sha(flic),
           "c45_frame":c,"frame_profile_delta_relative_db":mixer.db(mixer.rms(latest-new)/mixer.rms(new)),
           "c40":a,"c43_color":b,"profile_delta_relative_db":mixer.db(mixer.rms(new-old)/mixer.rms(old))}
    (out/"qualification.json").write_text(json.dumps(q,indent=2,allow_nan=False)+"\n")
    print(json.dumps(q,indent=2,allow_nan=False),flush=True)
if __name__=="__main__":run(pathlib.Path(sys.argv[1]))
