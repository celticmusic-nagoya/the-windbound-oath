"""Source-only qualification, no protected game audio or score."""
import array, hashlib, json, math, pathlib, re, subprocess, sys, urllib.parse, urllib.request, zipfile

REPO = "sfzinstruments/Discord-SFZ-GM-Bank"
REV = "7a9c478fe331f94f246d33332f0adedb25bbbe27"
DIR = "Discord GM/Melodic/105-Sitar"
PINS = {"readme.md": "7169ea9bc32979b80f270b56ff02a7913cbb99fd",
        "Sitar.sfz": "5c462f450addd007a2d125ddc049fe0bfcf5f4d3",
        "SitarSliding.sfz": "15dd0878cd842808f9fada7cd4256ee66bd9dab0",
        "Str01.flac": "9582a94e1e442bb6e179f9ffe750739a311ae01d",
        "Ssld01.flac": "fe4bea1a72a356969d206449ae9e37a8162b2812"}
NAMES = list(PINS)[:3] + [f"Str{i:02}.flac" for i in range(1,27)] + [f"Ssld{i:02}.flac" for i in range(1,20)]
def get(url):
    req = urllib.request.Request(url, headers={"User-Agent":"TWO-source-qualification"})
    with urllib.request.urlopen(req, timeout=45) as resp:
        return resp.read()
def blob(b):
    return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
def sha(b): return hashlib.sha256(b).hexdigest()
def cmd(*args): return subprocess.check_output(args, stderr=subprocess.PIPE)
def roots(s):
    out = {}
    for key,name in re.findall(r"pitch_keycenter=([a-g]#?\d)\s+[^\n]*?sample=([^\s]+\.flac)",s,re.I):
        out[name.split("/")[-1]] = key.lower()
    return out
def pitch_diagnostic(pcm, key):
    # SFZ octave convention not assumed; inspect expected and adjacent octaves.
    x=array.array("f"); x.frombytes(pcm)
    if sys.byteorder != "little": x.byteswap()
    x=x[1200:13200]
    if len(x)<2400: return {"status":"short"}
    avg=sum(x)/len(x); x=[v-avg for v in x]
    n=key[:-1]; octv=int(key[-1]); pc={"c":0,"c#":1,"d":2,"d#":3,"e":4,"f":5,"f#":6,"g":7,"g#":8,"a":9,"a#":10,"b":11}[n]
    nominal=440*2**(((octv+1)*12+pc-69)/12)
    candidates=[]
    for octshift in (-1,0,1):
        f=nominal*2**octshift
        if f<25 or f>2000: continue
        for lag in range(max(2,int(12000/f*0.93)),int(12000/f*1.07)+2):
            a=x[:-lag]; b=x[lag:]; denom=math.sqrt(sum(v*v for v in a)*sum(v*v for v in b))
            corr=sum(v*w for v,w in zip(a,b))/denom if denom else 0
            candidates.append((corr,lag,octshift))
    if not candidates: return {"status":"unresolved"}
    corr,lag,shift=max(candidates)
    return {"status":"diagnostic_only","nominal_hz_c4_midi60":nominal,"correlation":corr,"estimate_hz":12000/lag,"octave_offset":shift}
def main():
    out=pathlib.Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True)
    d=out/"source"; d.mkdir()
    listing=json.loads(get(f"https://api.github.com/repos/{REPO}/contents/{urllib.parse.quote(DIR)}?ref={REV}"))
    entries={e["name"]:e for e in listing if e["type"]=="file"}
    if not set(NAMES)<=entries.keys(): raise RuntimeError("missing upstream names: "+str(set(NAMES)-entries.keys()))
    receipt={"repo":REPO,"revision":REV,"directory":DIR,"license":"CC0 per pinned contributor readme","files":{},"limitations":["sample-level decode and pitch diagnostics only","not independent listening or native SFZ qualification"]}
    for name in NAMES:
        e=entries[name]; b=get(f"https://raw.githubusercontent.com/{REPO}/{REV}/{urllib.parse.quote(DIR+'/'+name)}")
        if len(b)!=e["size"] or blob(b)!=e["sha"] or (name in PINS and blob(b)!=PINS[name]): raise RuntimeError("byte identity mismatch "+name)
        (d/name).write_bytes(b)
        receipt["files"][name]={"bytes":len(b),"sha256":sha(b),"git_blob":blob(b)}
    if "CC0 license" not in (d/"readme.md").read_text(): raise RuntimeError("rights declaration changed")
    normal=(d/"Sitar.sfz").read_text(); slide=(d/"SitarSliding.sfz").read_text()
    mapping=roots(normal)|roots(slide)
    if set(mapping)!=set(NAMES[3:]): raise RuntimeError("SFZ sample mapping mismatch")
    corrected=slide.replace("sample=IndianStrings/Sitar/","sample=")
    if corrected==slide or any("/" in n for n in re.findall(r"sample=([^\s]+)",corrected)): raise RuntimeError("unexpected slide path")
    (d/"SitarSliding.local.sfz").write_text(corrected)
    for name in NAMES[3:]:
        p=d/name
        if p.read_bytes()[:4]!=b"fLaC": raise RuntimeError("not FLAC "+name)
        meta=json.loads(cmd("ffprobe","-v","error","-show_streams","-show_format","-of","json",str(p)))
        cmd("ffmpeg","-v","error","-xerror","-i",str(p),"-f","null","-")
        pcm=cmd("ffmpeg","-v","error","-xerror","-i",str(p),"-t","1.2","-ac","1","-ar","12000","-f","f32le","-")
        f=receipt["files"][name]; f.update({"decode":"PASS","format":meta["streams"][0]["codec_name"],"channels":meta["streams"][0]["channels"],"sample_rate":meta["streams"][0]["sample_rate"],"duration":meta["format"].get("duration"),"sfz_root":mapping[name],"pitch":pitch_diagnostic(pcm,mapping[name])})
    receipt["summary"]={"strict_decode_pass":len(NAMES)-3,"normal":26,"slide":19,"path_fix":"SitarSliding.local.sfz; original unchanged"}
    (d/"qualification.json").write_text(json.dumps(receipt,indent=2))
    with zipfile.ZipFile(out/"TWO-CC0-Sitar-source.zip","w",zipfile.ZIP_DEFLATED) as z:
        for p in sorted(d.iterdir()): z.write(p,p.name)
    with zipfile.ZipFile(out/"TWO-CC0-Sitar-source.zip") as z:
        assert z.testzip() is None
    print(json.dumps(receipt["summary"]))
    print("ZIP SHA256",sha((out/"TWO-CC0-Sitar-source.zip").read_bytes()))
if __name__=="__main__": main()
