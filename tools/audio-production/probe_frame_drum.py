"""C44: native transient-preserving color comparison on public CC0 frame drum.
Not a bodhran or project recording. Metrics only, no source redistribution.
"""
import json, pathlib, subprocess, sys, tempfile, urllib.request, urllib.parse
import numpy as np
import mix_airwindows_stems as mix
import probe_airwindows_vst3 as aw
from probe_preamp_colors import COLORS
from stage_public_vsco_cello import blob

REV="c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e"
ROOT="https://raw.githubusercontent.com/sgossner/VCSL/"+REV+"/"
BASE="Membranophones/Struck Membranophones/Frame Drum/"
PINS={
 "open":("HDrumL_Hit_v2_rr1_Sum.wav","d1178f9bc9be4abd7d3e3b02916b232dafc8d470",659856),
 "muted":("HDrumL_HitMuted_v2_rr1_Sum.wav","401c1638c3e7bf730a275575c64cc1e0658a3e17",305388),
 "hand":("HDrumL_Hand_rr1_Sum.wav","74752d50a1f86b25cc9a7f5c06c7d2420b27cfe7",205484),
}
FS=mix.FS

def fetch(path,h,n):
    with urllib.request.urlopen(ROOT+urllib.parse.quote(path),timeout=40) as f: b=f.read(n+1)
    mix.require(len(b)==n and blob(b)==h,"source pin mismatch")
    return b

def decode(raw):
    b=subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i","pipe:0","-map","0:a:0",
                      "-ac","2","-ar",str(FS),"-f","f32le","pipe:1"],
                     input=raw,capture_output=True,check=True,timeout=60).stdout
    mix.require(len(b)%8==0 and FS//10*8<len(b)<=FS*10*8,"invalid source length")
    x=np.frombuffer(b,dtype="<f4").reshape(-1,2).T.copy()
    mix.require(np.isfinite(x).all() and mix.peak(x)>1e-4,"invalid recording")
    # Same level and same onset for all candidates. Preserve source timing.
    return np.asarray(x*.42/mix.peak(x),dtype=np.float32)

def stats(x,start):
    n=x.shape[1]
    a=x[:,start:min(start+1440,n)]
    mix.require(a.shape[1]>=480 and mix.rms(a)>1e-7,"invalid attack window")
    e=np.sum(np.abs(np.fft.rfft(x*np.hanning(n),axis=1))**2,axis=0)
    f=np.fft.rfftfreq(n,1/FS)
    low=float(e[(f>=30)&(f<250)].sum()/e.sum())
    return {"attack_rms":mix.rms(a),"attack_peak":mix.peak(a),"crest_db":mix.db(mix.peak(x)/mix.rms(x)),
            "low_fraction":low,"peak":mix.peak(x)}

def process(bundle,name,values,wet,x):
    y,receipt=mix.fx(bundle,name,values,x,False)
    y,_=mix.match(y,x)
    z=np.asarray((1-wet)*x+wet*y,dtype=np.float32)
    z,_=mix.match(z,x)
    mix.verify(z,x.shape[1])
    return z,receipt

def run(out):
    license=fetch("LICENSE","0e259d42c996742e9e3cba14c677129b2c1b6311",7048)
    readme=fetch("README.md","655eaa2be2a415dfa526bf6e7729aa40590ac0e8",4365)
    mix.require(b"CC0" in license and b"CC0" in readme,"license evidence")
    aw.EFFECTS.update({name:labels for name,(labels,_,_) in COLORS.items()})
    release=json.loads(aw.fetch(aw.API,2*1024*1024));asset=aw.resolve(release)
    mix.require(asset["id"]==aw.PINNED_ASSET and asset["digest"]=="sha256:"+aw.PINNED_SHA,"release changed")
    archive=aw.fetch(asset["browser_download_url"],aw.MAX_ARCHIVE)
    mix.require(len(archive)==asset["size"] and mix.sha(archive)==aw.PINNED_SHA,"archive SHA")
    results={}
    with tempfile.TemporaryDirectory() as td:
        bundle,binary=aw.unpack_bundle(archive,pathlib.Path(td))
        mix.require(mix.sha(binary.read_bytes())==aw.PINNED_BINARY,"binary SHA")
        for role,(name,h,n) in PINS.items():
            raw=fetch(BASE+name,h,n);x=decode(raw)
            start=int(np.flatnonzero(np.max(np.abs(x),axis=0)>=.042)[0])
            a=stats(x,start)
            legacy,old=mix.process_stem(bundle,"bodhran",x,False)
            candidates=[("c40",legacy,old)]
            for effect,params,wet in [("Density",(.40,0,.85,.75),.22),("Mojo",(.50,),.25),("TransDesk",(),.22)]:
                y,receipt=process(bundle,effect,params,wet,x)
                candidates.append((effect,y,receipt))
            rows={}
            for effect,y,receipt in candidates:
                b=stats(y,start)
                attack=mix.db(b["attack_rms"]/a["attack_rms"])
                low_delta=mix.db(np.sqrt(max(b["low_fraction"],1e-12)/max(a["low_fraction"],1e-12)))
                crest=b["crest_db"]-a["crest_db"]
                error=mix.db(mix.rms(y)/mix.rms(x))
                mix.require(abs(error)<.01 and b["peak"]<1,"RMS or peak gate")
                rows[effect]={"attack_delta_db":attack,"low_energy_delta_db":low_delta,"crest_delta_db":crest,
                              "rms_error_db":error,"waveform_delta_db":mix.db(mix.rms(y-x)/mix.rms(x)),
                              "stats":b,"state":receipt,
                              "preservation_gate":"PASS" if abs(attack)<=.5 and abs(low_delta)<=.5 and abs(crest)<=.75 else "HOLD"}
            results[role]={"source":name,"source_sha256":mix.sha(raw),"source_git_blob":h,
                           "frames":x.shape[1],"onset_frame":start,"dry":a,"candidates":rows}
    q={"status":"MEASURED","input_kind":"public_cc0_frame_drum_not_bodhran","license":"CC0-1.0",
       "attribution":"Versilian Community Sample Library / Versilian Studios and contributors",
       "source_revision":REV,"license_sha256":mix.sha(license),"asset_sha256":aw.PINNED_SHA,
       "thresholds":{"attack_db":.5,"low_band_db":.5,"crest_db":.75},"results":results,
       "project_audio":"NOT_RUN","listening":"NOT_RUN","adoption":"NOT_REQUESTED"}
    out.mkdir(parents=True,exist_ok=False)
    (out/"qualification.json").write_text(json.dumps(q,indent=2,allow_nan=False)+"\n")
    print(json.dumps(q,indent=2,allow_nan=False),flush=True)

if __name__=="__main__":run(pathlib.Path(sys.argv[1]))
