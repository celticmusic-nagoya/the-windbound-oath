"""Stage a small exact FSD50K CC0 clip subset, never the whole dataset.
Technical acquisition only, no project audio, no production grant.
"""
import hashlib, io, json, pathlib, re, subprocess, sys, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
BASE="https://zenodo.org/records/4060432/files/"
META=BASE+"FSD50K.metadata.zip?download=1"
INDEX="https://zenodo.org/records/11176815/files/fsd50k_index_1.0.json?download=1"
MIRROR="https://huggingface.co/datasets/Fhrozen/FSD50k/resolve/main/clips/"
def get(url,cap):
    req=urllib.request.Request(url,headers={"User-Agent":"TWO-audio-source-qualification/1.0"})
    with urllib.request.urlopen(req,timeout=40) as f:
        b=f.read(cap+1)
    if not b or len(b)>cap: raise ValueError("response exceeds bounded size: "+url)
    return b
def md5(b): return hashlib.md5(b).hexdigest()
def sha(b): return hashlib.sha256(b).hexdigest()
def main(out):
    out.mkdir(parents=True,exist_ok=False)
    m=get(META,48_000_000); i=get(INDEX,32_000_000)
    assert md5(m)=="b9ea0c829a411c1d42adb9da539ed237",md5(m)
    assert md5(i)=="3317c25426cb3f539eea2b94651c14ba",md5(i)
    index=json.loads(i)["clips"]; rows=[]
    with zipfile.ZipFile(io.BytesIO(m)) as z:
        for split in ("dev","eval"):
            member=next(n for n in z.namelist() if n.endswith(split+"_clips_info_FSD50K.json"))
            for k,v in json.loads(z.read(member)).items():
                if v.get("uploader")!="ldk1609" or k not in index: continue
                if not re.fullmatch(r"https?://creativecommons\.org/publicdomain/zero/1\.0/?",v.get("license","")): continue
                a=re.fullmatch(r"violin arco (non vib|vib) ([A-G]#?[3456])\.aif[f]?",v["title"],re.I)
                if not a: continue
                p,digest=index[k]["audio"]
                if p!=f"FSD50K.{split}_audio/{k}.wav" or not re.fullmatch(r"[0-9a-f]{32}",digest): raise ValueError("index mismatch")
                rows.append(dict(id=k,split=split,style=a[1],note=a[2],title=v["title"],uploader=v["uploader"],license=v["license"],md5=digest,official=f"https://freesound.org/people/ldk1609/sounds/{k}/"))
    # Select bounded pitch coverage, prioritizing non-vibrato; duplicate styles separate.
    selected=[]
    for note in ("G3","B3","D4","E4","F#4","G4","A4","B4","D5","E5","G5"):
        for style in ("non vib","vib"):
            matches=[r for r in rows if r["note"]==note and r["style"]==style]
            if matches: selected.append(sorted(matches,key=lambda r:int(r["id"]))[0])
    assert len(selected)>=6,("insufficient CC0 samples",rows)
    def one(r):
        url=MIRROR+r["split"]+"/"+r["id"]+".wav"
        b=get(url,8_000_000)
        assert md5(b)==r["md5"],("audio MD5 mismatch",r["id"],md5(b))
        assert b[:4]==b"RIFF" and b[8:12]==b"WAVE"
        subprocess.run(["ffmpeg","-v","error","-xerror","-i","pipe:0","-f","null","-"],input=b,check=True)
        name=r["id"]+".wav"; (out/name).write_bytes(b)
        return dict(r,file=name,bytes=len(b),sha256=sha(b),source=url)
    with ThreadPoolExecutor(max_workers=4) as pool: got=list(pool.map(one,selected))
    result=dict(status="TECHNICAL_SOURCE_ACQUISITION_ONLY",dataset="FSD50K 4060432; individual clip license CC0, collection CC BY not imported into music",index_md5=md5(i),index_sha256=sha(i),metadata_md5=md5(m),metadata_sha256=sha(m),audio_representation="dataset WAV, not original stereo AIFF",source_rights="individual CC0 metadata checked; current original-page and production review pending",recordings=got)
    (out/"receipt.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__": main(pathlib.Path(sys.argv[1]))
