"""C42: qualify no-activation preamp-color alternatives on pinned public CC0 recordings.
No protected music, credentials, plugin distribution, or adoption. Publish metrics only.
"""
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

import numpy as np
import pedalboard
import probe_airwindows_vst3 as aw
import stage_public_vsco_cello as cello
import stage_public_vsco_solo_violin as violin

FS=48000
# Source contracts from baconpaul/airwin2rack 317df39, src/autogen_airwin/*.cpp.
# Normalized controls, not equivalent to Waves hardware models.
COLORS={
    "Tube2": (("Input","Tube"), (.50,.35), (.55,.65)),
    "Density": (("Density","Highpass","Out Level","Dry/Wet"), (.24,.0,.85,.35), (.40,.0,.85,.75)),
    "Mojo": (("Input",), (.50,), (.60,)),
    "Spiral2": (("Input","Highpass","Presence","Output","Dry/Wet"), (.50,.0,.5,.90,.35), (.58,.0,.65,.90,.75)),
    "TransDesk": ((), (), ()),
}
SOURCE_BLOBS={
    "Tube2":"11d7d9356642b8d99423e83aa7028ff85d25e9a9",
    "Density":"c19b9646df8b6f64608e78cf74d914f231e77b4f",
    "Mojo":"345dc036d84bacefeeab4bb35025bd9d5fb37959",
    "Spiral2":"2c2470d6eb9674ab73ef869fef508815bf883144",
    "TransDesk":"250ab4482a2374e24fef28aab269575c9da146a1",
}
def require(ok,msg):
    if not ok: raise ValueError(msg)
def rms(x):
    return float(np.sqrt(np.mean(np.square(x,dtype=np.float64))))
def db(x):
    return float(20*np.log10(max(float(x),1e-12)))
def sha(x):
    return hashlib.sha256(x).hexdigest()
def peak(x):
    return float(np.max(np.abs(x)))
def decode(raw):
    b=subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i","pipe:0","-map","0:a:0",
                      "-ac","2","-ar",str(FS),"-t","5","-f","f32le","pipe:1"],
                     input=raw,capture_output=True,check=True,timeout=60).stdout
    require(len(b)%8==0 and FS*8<=len(b)<=FS*5*8,"invalid excerpt")
    x=np.frombuffer(b,dtype="<f4").reshape(-1,2).T.copy()
    require(np.isfinite(x).all() and peak(x)>1e-4,"invalid signal")
    return np.asarray(x*(.42/peak(x)),dtype=np.float32)
def spectral(x):
    # Relative broad-band energy ratios on equal-length, RMS-matched excerpts.
    w=np.hanning(x.shape[1])
    e=np.sum(np.abs(np.fft.rfft(x*w,axis=1))**2,axis=0)
    f=np.fft.rfftfreq(x.shape[1],1/FS)
    total=float(e.sum())
    return {name:float(e[(f>=lo)&(f<hi)].sum()/total) for name,lo,hi in
            (("low",20,250),("mid",250,2000),("presence",2000,6000),("air",6000,20000))}
def render(bundle,name,values,x):
    p=pedalboard.load_plugin(str(bundle))
    p.raw_state=aw.make_state(bytes(p.raw_state),name,values)
    def check():
        _,_,s,_=aw.state_parts(bytes(p.raw_state))
        require(s.get("currentProcessorName")==name,"wrong named processor")
        actual=[float(s.get("awp_"+str(i))) for i in range(len(values))]
        require(all(abs(a-b)<1e-5 for a,b in zip(actual,values)),"wrong parameter readback")
        return actual
    check()
    y=p.process(x.copy(),FS,buffer_size=512,reset=False)
    actual=check()
    require(y.shape==x.shape and np.isfinite(y).all() and 0<peak(y)<1 and rms(y)>1e-6,"invalid native output")
    gain=rms(x)/rms(y)
    require(.1<=gain<=10,"extreme gain compensation")
    z=np.asarray(y*gain,dtype=np.float32)
    require(peak(z)<1 and abs(db(rms(z)/rms(x)))<.01,"matched output headroom or RMS")
    diff=db(rms(z-x)/rms(x))
    require(diff>-100,"no measurable color response")
    record={"effect":name,"parameters":values,"readback":actual,"raw_peak":peak(y),"matched_peak":peak(z),
            "gain_db":db(gain),"rms_error_db":db(rms(z)/rms(x)),"matched_delta_relative_db":diff,
            "band_energy_fraction":spectral(z),"state_sha256":sha(bytes(p.raw_state))}
    return z,record
def run(out):
    aw.EFFECTS.update({name:labels for name,(labels,_,_) in COLORS.items()})
    aw.state_selftest()
    # Use exact license and public source identities, fetching only two recordings.
    meta={n:cello.fetch(n,*v) for n,v in cello.META.items()}
    require(b"CC0 1.0 Universal" in meta["LICENSE"] and b"ANY purpose" in meta["Readme.txt"],"CC0 terms mismatch")
    vn,vraw=violin.get(("A4_f",violin.PINS["A4_f"]))
    cn="susvib_D2_v1_1.wav";craw=cello.fetch(cello.BASE+cn,*cello.SAMPLES[cn])
    release=json.loads(aw.fetch(aw.API,2*1024*1024));asset=aw.resolve(release)
    require(asset["id"]==aw.PINNED_ASSET and asset["digest"]=="sha256:"+aw.PINNED_SHA,"upstream changed")
    blob=aw.fetch(asset["browser_download_url"],aw.MAX_ARCHIVE)
    require(len(blob)==asset["size"] and sha(blob)==aw.PINNED_SHA,"archive SHA")
    results={}
    with tempfile.TemporaryDirectory() as td:
        bundle,binary=aw.unpack_bundle(blob,pathlib.Path(td))
        require(sha(binary.read_bytes())==aw.PINNED_BINARY,"binary SHA")
        for role,source,raw in (("violin",vn,vraw),("cello",cn,craw)):
            x=decode(raw)
            rows=[]
            for name,(labels,low,high) in COLORS.items():
                a,lo=render(bundle,name,low,x)
                rec={"labels":labels,"source_blob":SOURCE_BLOBS[name],"gentle":lo}
                if high!=low:
                    b,hi=render(bundle,name,high,x)
                    delta=db(rms(a-b)/rms(x))
                    require(delta>-100,"matched parameter response indistinguishable")
                    rec.update(strong=hi,matched_parameter_delta_relative_db=delta)
                rows.append(rec)
            # Existing native PurestDrive baseline on the SAME recordings.
            _,control=render(bundle,"PurestDrive",(.65,),x)
            results[role]={"source":source,"source_sha256":sha(raw),"source_git_blob":cello.blob(raw),
                           "frames":x.shape[1],"input_peak":peak(x),"input_rms":rms(x),
                           "input_band_energy_fraction":spectral(x),"existing_control":control,"colors":rows}
    q={"status":"PASS","input":"public CC0 source excerpts only","source_revision":cello.REV,"license":"CC0-1.0",
       "attribution":cello.CREDIT,"license_sha256":sha(meta["LICENSE"]),"asset_sha256":aw.PINNED_SHA,
       "binary_sha256":aw.PINNED_BINARY,"pedalboard":pedalboard.__version__,"numpy":np.__version__,
       "results":results,"comparison":"RMS matched, not LUFS matched; broad spectral metrics are not listening judgments",
       "project_audio":"NOT_RUN","listening":"NOT_RUN","adoption":"NOT_REQUESTED"}
    out.mkdir(parents=True,exist_ok=False)
    (out/"qualification.json").write_text(json.dumps(q,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(q,indent=2,allow_nan=False),flush=True)

if __name__=="__main__":
    run(pathlib.Path(sys.argv[1]))
