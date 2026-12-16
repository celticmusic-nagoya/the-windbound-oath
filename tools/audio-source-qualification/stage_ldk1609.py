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
                a=re.fullmatch(r"violin arco (non vib|vib) ([A-G]#?[23456])\.aif[f]?",v["title"],re.I)
                if not a: continue
                p,digest=index[k]["audio"]
                if p!=f"FSD50K.{split}_audio/{k}.wav" or not re.fullmatch(r"[0-9a-f]{32}",digest): raise ValueError("index mismatch")
                rows.append(dict(id=k,split=split,style=a[1],note=a[2],title=v["title"],uploader=v["uploader"],license=v["license"],md5=digest,official=f"https://freesound.org/people/ldk1609/sounds/{k}/"))
    # Source notation is one octave below scientific pitch notation for the
    # previous nine verified clips. Do not treat names as measured roots.
    # Prioritize missing low and medium non-vibrato source notes; do not redownload
    # the nine exact archived recordings. Bound the selection and verify local pitch.
    known={"55898","55896","55899","55913","55952","55923","55936","55939","55953"}
    pitch_class={"C":0,"D":2,"E":4,"F":5,"G":7,"A":9,"B":11}
    def nominal(r):
        n=r["note"];return (int(n[-1])+1)*12+pitch_class[n[0]]+int("#" in n)
    available=[r for r in rows if r["id"] not in known and r["style"]=="non vib" and 43<=nominal(r)<=64]
    selected=[]
    for n in sorted(set(map(nominal,available))):
        selected.append(min((r for r in available if nominal(r)==n),key=lambda r:int(r["id"])))
    assert 3<=len(selected)<=22,("insufficient or excessive low/mid non-vib recordings",selected)
    print("Low/mid candidates: "+json.dumps(selected),flush=True)
    def one(r):
        url=MIRROR+r["split"]+"/"+r["id"]+".wav"
        b=get(url,8_000_000)
        assert md5(b)==r["md5"],("audio MD5 mismatch",r["id"],md5(b))
        assert b[:4]==b"RIFF" and b[8:12]==b"WAVE"
        subprocess.run(["ffmpeg","-v","error","-xerror","-i","pipe:0","-f","null","-"],input=b,check=True)
        name=r["id"]+".wav"; (out/name).write_bytes(b)
        return dict(r,file=name,bytes=len(b),sha256=sha(b),source=url)
    with ThreadPoolExecutor(max_workers=4) as pool: got=list(pool.map(one,selected))
    result=dict(status="TECHNICAL_SOURCE_ACQUISITION_ONLY",selection="LOW_MID_NONVIB_EXTENSION_V1; nominal labels are not measured pitch; nine previous IDs excluded",dataset="FSD50K 4060432; individual clip license CC0, collection CC BY not imported into music",index_md5=md5(i),index_sha256=sha(i),metadata_md5=md5(m),metadata_sha256=sha(m),audio_representation="dataset WAV, not original stereo AIFF",source_rights="individual CC0 metadata checked; current original-page and production review pending",recordings=got)
    (out/"receipt.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__": main(pathlib.Path(sys.argv[1]))
