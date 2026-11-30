"""C40: bounded, offline, non-destructive VST3 stem mixer.
Local private use: python mix_airwindows_stems.py mix manifest.json official.zip new-output-dir
Public CI: python mix_airwindows_stems.py selftest new-output-dir (synthetic only).
Manifest: {"sample_rate":48000,"loop":true,"stems":{"lead":{"file":"lead.wav","sha256":"..."},
"short_bows":{...},"cello":{...},"bodhran":{...}}}. Stereo PCM WAVs, same aligned length.
Optional manifest "profile":"c43-color" or "c45-frame"; omitted profile retains C40.
Preserve source mix weights in the stems. No external upload. Output is an unadopted candidate.
"""
import argparse
import hashlib
import json
import math
import pathlib
import re
import subprocess
import tempfile
import wave

import numpy as np
import pedalboard
import probe_airwindows_vst3 as aw

FS = 48000
# Drive / Tape Slam,Bump / wet amount: exploratory, not listening-approved.
PRESETS = {
    "lead": (.70, (.51,.18), .24),
    "short_bows": (.65, (.50,.16), .22),
    "cello": (.80, (.52,.30), .28),
    "bodhran": (.85, (.53,.33), .30),
}
# C42 proven native color candidates; single stage, not serial overprocessing.
PROFILES = ("c40", "c43-color", "c45-frame")
COLOR_PRESETS = {
    "lead": ("Tube2", (.50,.35), .35),
    "short_bows": ("TransDesk", (), .22),
    "cello": ("Mojo", (.50,), .28),
}
MAX_FRAMES = FS * 180

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def rms(x):
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64))))

def db(x):
    return 20 * math.log10(max(float(x), 1e-12))

def peak(x):
    return float(np.max(np.abs(x)))

def verify(x, n=None):
    require(x.ndim == 2 and x.shape[0] == 2 and 0 < x.shape[1] <= MAX_FRAMES, "invalid stereo frames")
    require(n is None or x.shape[1] == n, "unaligned stems")
    require(np.isfinite(x).all() and peak(x) < 1 and rms(x) > 1e-7, "invalid/clipped/silent signal")

def fx(bundle, name, values, x, loop):
    p = pedalboard.load_plugin(str(bundle))
    p.raw_state = aw.make_state(bytes(p.raw_state), name, values)
    def readback():
        _, _, s, _ = aw.state_parts(bytes(p.raw_state))
        require(s.get("currentProcessorName") == name, "wrong effect")
        actual = [float(s.get("awp_"+str(i))) for i in range(len(values))]
        require(all(abs(a-b)<1e-5 for a,b in zip(actual,values)), "parameter mismatch")
        return actual
    readback()
    # Prime full preceding periods without resetting before the final period.
    if loop:
        for _ in range(2):
            p.process(x.copy(), FS, buffer_size=512, reset=False)
    y = p.process(x.copy(), FS, buffer_size=512, reset=False)
    actual = readback()
    verify(y, x.shape[1])
    return y, {"name":name,"readback":actual,"state_sha256":sha(bytes(p.raw_state))}

def match(x, target):
    g = rms(target)/rms(x)
    require(.25 <= g <= 4, "gain compensation outside bound")
    return np.asarray(x*g, dtype=np.float32), db(g)

def process_stem(bundle, role, x, loop, profile="c40"):
    verify(x)
    require(profile in PROFILES,"unknown mix profile")
    presets = COLOR_PRESETS if profile=="c43-color" else (
        {**COLOR_PRESETS,"bodhran":("TransDesk", (), .22)} if profile=="c45-frame" else {})
    if role in presets:
        from probe_preamp_colors import COLORS
        aw.EFFECTS.update({name:labels for name,(labels,_,_) in COLORS.items()})
        name,values,wet=presets[role]
        scale=.42/peak(x)
        z=np.asarray(x*scale,dtype=np.float32)
        b,p1=fx(bundle,name,values,z,loop)
        b,wet_gain=match(b,z)
        y=np.asarray(((1-wet)*z+wet*b)/scale,dtype=np.float32)
        y,final_gain=match(y,x)
        verify(y,x.shape[1])
        return y,{"role":role,"profile":profile,"wet":wet,"effects":[p1],
                  "wet_gain_db":wet_gain,"final_gain_db":final_gain,
                  "input_rms":rms(x),"output_rms":rms(y),
                  "delta_relative_db":db(rms(y-x)/rms(x)),"peak":peak(y)}
    drive,tape,wet = PRESETS[role]
    scale = .60/peak(x)
    z = np.asarray(x*scale, dtype=np.float32)
    a, p1 = fx(bundle,"PurestDrive",(drive,),z,loop)
    b, p2 = fx(bundle,"Tape",tape,a,loop)
    b, wet_gain = match(b,z)
    y = np.asarray(((1-wet)*z+wet*b)/scale,dtype=np.float32)
    y, final_gain = match(y,x)
    verify(y,x.shape[1])
    return y, {"role":role,"profile":"c40","wet":wet,"effects":[p1,p2],"wet_gain_db":wet_gain,
               "final_gain_db":final_gain,"input_rms":rms(x),"output_rms":rms(y),
               "delta_relative_db":db(rms(y-x)/rms(x)), "peak":peak(y)}

def write_wav(path,x):
    # Exact 24-bit PCM encoding; no limiter or silent clipping.
    verify(x)
    q=np.rint(x.T.astype(np.float64)*8388608).astype(np.int32)
    require(np.max(q)<=8388607 and np.min(q)>=-8388608, "PCM clipping")
    b=np.stack([q&255,(q>>8)&255,(q>>16)&255],axis=-1).astype(np.uint8)
    with wave.open(str(path),"wb") as f:
        f.setnchannels(2); f.setsampwidth(3); f.setframerate(FS); f.writeframes(b.tobytes())

def load_wav(path,expected):
    require(path.is_file() and path.stat().st_size <= MAX_FRAMES*8+65536, "bad WAV size")
    require(re.fullmatch("[0-9a-f]{64}",expected or "") is not None, "missing SHA256")
    data=path.read_bytes()
    require(sha(data)==expected,"input hash mismatch")
    import io
    with wave.open(io.BytesIO(data),"rb") as f:
        n=f.getnframes(); width=f.getsampwidth()
        require(f.getnchannels()==2 and f.getframerate()==FS and width in (2,3,4) and 0<n<=MAX_FRAMES,"unsupported WAV")
        raw=f.readframes(n)
    require(len(raw)==n*2*width,"truncated WAV")
    if width==3:
        b=np.frombuffer(raw,dtype=np.uint8).reshape(-1,3).astype(np.int32)
        q=b[:,0]|(b[:,1]<<8)|(b[:,2]<<16)
        q=(q^0x800000)-0x800000
    else:
        q=np.frombuffer(raw,dtype="<i"+str(width))
    x=np.asarray(q.reshape(-1,2).T/(2**(8*width-1)),dtype=np.float32)
    verify(x)
    return x

def measure(path):
    p=subprocess.run(["ffmpeg","-nostdin","-hide_banner","-i",str(path),"-af",
                      "loudnorm=I=-20:TP=-1:LRA=7:print_format=json","-f","null","-"],
                     capture_output=True,text=True,timeout=90,check=True)
    m=re.search(r'\{\s*"input_i".*?\}',p.stderr,re.S)
    require(m is not None,"loudness measurement missing")
    j=json.loads(m.group())
    result={"lufs":float(j["input_i"]),"true_peak_dbtp":float(j["input_tp"]),"lra":float(j["input_lra"])}
    require(all(math.isfinite(v) for v in result.values()),"invalid loudness")
    return result

def seam(x):
    w=min(2400,x.shape[1]//2)
    return {"jump":peak(x[:,0]-x[:,-1]),"side_rms_delta_db":abs(db(rms(x[:,:w]))-db(rms(x[:,-w:])))}

def mix(bundle,stems,loop,out,synthetic,profile="c40",input_kind=None):
    require(profile in PROFILES,"unknown mix profile")
    require(set(stems)==set(PRESETS),"four expected roles required")
    n=next(iter(stems.values())).shape[1]
    require(n>=FS*4,"at least 4 seconds for loudness comparison")
    for x in stems.values(): verify(x,n)
    dry=np.sum(list(stems.values()),axis=0,dtype=np.float64).astype(np.float32)
    verify(dry)
    records=[]; wet=[]
    for role in PRESETS:
        y,r=process_stem(bundle,role,stems[role],loop,profile)
        records.append(r); wet.append(y)
        require(abs(db(rms(y)/rms(stems[role])))<.01,"stem RMS mismatch")
    mixed=np.sum(wet,axis=0,dtype=np.float64).astype(np.float32)
    verify(mixed,n)
    # Measure integrated loudness and use only one common gain on the processed mix.
    # No compression/limiting or individual fader changes for loudness matching.
    out.mkdir(parents=True,exist_ok=False)
    write_wav(out/"reference.wav",dry)
    write_wav(out/"candidate.wav",mixed)
    m0,m1=measure(out/"reference.wav"),measure(out/"candidate.wav")
    correction=m0["lufs"]-m1["lufs"]
    require(abs(correction)<=3,"master gain correction outside bound")
    mixed=np.asarray(mixed*10**(correction/20),dtype=np.float32)
    verify(mixed,n)
    write_wav(out/"candidate.wav",mixed)
    m2=measure(out/"candidate.wav")
    require(abs(m2["lufs"]-m0["lufs"])<=.15,"LUFS mismatch")
    require(max(m0["true_peak_dbtp"],m2["true_peak_dbtp"])<=-1,"true peak headroom")
    require(abs(m2["lra"]-m0["lra"])<=1.5,"dynamic range shift")
    s0,s1=seam(dry),seam(mixed)
    if loop:
        require(s1["jump"]<=max(.004,s0["jump"]+.002),"loop jump regression")
        require(s1["side_rms_delta_db"]<=s0["side_rms_delta_db"]+1,"loop boundary RMS regression")
    result={"status":"PASS","synthetic_only":synthetic,"profile":profile,
            "input_kind":input_kind or ("synthetic" if synthetic else "local_manifest"),"sample_rate":FS,"frames":n,"loop":loop,
            "stems":records,"reference":m0,"candidate":m2,"gain_db":correction,
            "reference_seam":s0,"candidate_seam":s1,"mix_delta_relative_db":db(rms(mixed-dry)/rms(dry)),
            "sha256":{p.name:sha(p.read_bytes()) for p in (out/"reference.wav",out/"candidate.wav")},
            "listening":"NOT_RUN","adoption":"NOT_REQUESTED"}
    (out/"qualification.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2),flush=True)
    return result

def with_bundle(blob,stems,loop,out,synthetic,profile="c40",input_kind=None):
    require(sha(blob)==aw.PINNED_SHA,"unqualified archive")
    with tempfile.TemporaryDirectory() as tmp:
        bundle,binary=aw.unpack_bundle(blob,pathlib.Path(tmp))
        require(sha(binary.read_bytes())==aw.PINNED_BINARY,"unqualified binary")
        return mix(bundle,stems,loop,out,synthetic,profile,input_kind)

def acquire_pinned_archive():
    # Publisher asset 802650864, independently qualified in C38-C44.
    # No mutable release discovery or unauthenticated REST quota dependency.
    url="https://github.com/baconpaul/airwin2rack/releases/download/DAWPlugin/AirwindowsConsolidated-2026-11-28-317df39-Linux.zip"
    data=aw.fetch(url,aw.MAX_ARCHIVE)
    require(len(data)==33143401 and sha(data)==aw.PINNED_SHA,"pinned archive size or SHA mismatch")
    return data

def selftest(out):
    # Four different deterministic non-musical periodic waveforms, no project audio.
    t=np.arange(FS*6,dtype=np.float64)/FS
    env=.65+.35*np.cos(2*np.pi*2*t)
    stems={}
    for role,freq,amp in (("lead",439,.11),("short_bows",331,.075),("cello",111,.10),("bodhran",67,.085)):
        s=amp*env*(.75*np.sin(2*np.pi*freq*t)+.25*np.sin(2*np.pi*freq*3*t))
        stems[role]=np.asarray([s,s*.85],dtype=np.float32)
    blob=acquire_pinned_archive()
    result=with_bundle(blob,stems,True,out,True)
    require(all(r["delta_relative_db"]>-100 for r in result["stems"]),"no processing effect")
    # Roundtrip 24-bit PCM; demonstrate exact SHA required on real input.
    p=out/"reference.wav"
    load_wav(p,result["sha256"][p.name])
    try:
        load_wav(p,"0"*64)
    except ValueError:
        pass
    else:
        raise AssertionError("wrong input SHA accepted")

def local(manifest,archive,out):
    j=json.loads(manifest.read_text(encoding="utf-8"))
    require(j["sample_rate"]==FS and isinstance(j["loop"],bool),"explicit sample rate and loop required")
    require(set(j["stems"])==set(PRESETS),"invalid stem roles")
    stems={}
    root=manifest.resolve().parent
    for role,s in j["stems"].items():
        p=(root/s["file"]).resolve()
        require(p.is_relative_to(root),"source outside manifest folder")
        stems[role]=load_wav(p,s["sha256"])
    require(archive.stat().st_size<=aw.MAX_ARCHIVE,"archive too large")
    profile=j.get("profile","c40")
    require(profile in PROFILES,"unknown mix profile")
    with_bundle(archive.read_bytes(),stems,j["loop"],out,False,profile)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="mode",required=True)
    a=s.add_parser("selftest"); a.add_argument("out",type=pathlib.Path)
    a=s.add_parser("mix"); a.add_argument("manifest",type=pathlib.Path); a.add_argument("archive",type=pathlib.Path); a.add_argument("out",type=pathlib.Path)
    args=p.parse_args()
    require(not args.out.exists(),"output directory must be new")
    if args.mode=="selftest": selftest(args.out)
    else: local(args.manifest,args.archive,args.out)
