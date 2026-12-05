"""Search pinned FSD50K metadata for specific publicly licensed bellows recordings.
No project audio, no authentication bypass; dataset subset may not contain these IDs."""
import hashlib,io,json,pathlib,sys,urllib.request,zipfile,subprocess
CANDIDATES={"368498":"lensson","485838":"PhonosUPF","485839":"PhonosUPF","537679":"PhonosUPF","522208":"fthrll"}
def get(url,cap):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"TWO-source-qualification/1.0"}),timeout=40) as f:
        b=f.read(cap+1)
    if not b or len(b)>cap: raise ValueError("bounded download exceeded")
    return b
def md5(x):return hashlib.md5(x).hexdigest()
def sha(x):return hashlib.sha256(x).hexdigest()
def main(out):
    out.mkdir(parents=True,exist_ok=False)
    m=get("https://zenodo.org/records/4060432/files/FSD50K.metadata.zip?download=1",48_000_000)
    i=get("https://zenodo.org/records/11176815/files/fsd50k_index_1.0.json?download=1",32_000_000)
    assert md5(m)=="b9ea0c829a411c1d42adb9da539ed237" and md5(i)=="3317c25426cb3f539eea2b94651c14ba"
    index=json.loads(i)["clips"]; found=[]; rejected=[]
    with zipfile.ZipFile(io.BytesIO(m)) as z:
        for split in ("dev","eval"):
            member=next(n for n in z.namelist() if n.endswith(split+"_clips_info_FSD50K.json"))
            rows=json.loads(z.read(member))
            for k,author in CANDIDATES.items():
                if k not in rows:continue
                row=rows[k]
                if row.get("uploader")!=author or row.get("license","").rstrip("/") not in ("http://creativecommons.org/publicdomain/zero/1.0","https://creativecommons.org/publicdomain/zero/1.0") or k not in index:
                    rejected.append({"id":k,"reason":"metadata mismatch"});continue
                name,digest=index[k]["audio"]
                assert name==f"FSD50K.{split}_audio/{k}.wav"
                url=f"https://huggingface.co/datasets/Fhrozen/FSD50k/resolve/main/clips/{split}/{k}.wav"
                try:
                    b=get(url,8_000_000)
                    assert md5(b)==digest and b[:4]==b"RIFF" and b[8:12]==b"WAVE"
                    subprocess.run(["ffmpeg","-v","error","-xerror","-i","pipe:0","-f","null","-"],input=b,check=True)
                except Exception as exc:
                    rejected.append({"id":k,"reason":str(exc)});continue
                (out/f"{k}.wav").write_bytes(b)
                found.append(dict(id=k,author=author,title=row["title"],license=row["license"],original=f"https://freesound.org/people/{author}/sounds/{k}/",source=url,md5=digest,sha256=sha(b),bytes=len(b)))
    receipt=dict(status="SOURCE_ACQUISITION" if found else "NO_MATCHING_RECORDINGS",metadata_sha256=sha(m),index_sha256=sha(i),found=found,rejected=rejected,absent=[k for k in CANDIDATES if k not in {x["id"] for x in found+rejected}],scope="source-only; dataset WAV, not original recording")
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt,indent=2))
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
