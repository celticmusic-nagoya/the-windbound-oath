"""Acquire a bounded, already-public CC BY 4.0 dulcimer subset. No TWO inputs."""
import hashlib, json, pathlib, sys, urllib.parse, urllib.request, wave, io
REV = '3a928e5af71259a9aaa672280f3867e039bb15c3'
ROOT = 'https://raw.githubusercontent.com/0x4D44/ferrosintesis/' + REV + '/'
BASE = 'tools/ferrosintesis-samples/freesound-src/'
PROV = 'crates/ferrosintesis-samples-ccby/PROVENANCE.md'
MANIFEST = '_readme_and_license_19445.txt'
# Root notes measured and relabelled upstream; original pack sound IDs and both hashes pinned.
SAMPLES = [
 ('A4',69,342914,'de6b8efc0a42a52ee9a1a43ec89f39ee2371e8bf','a04c3c1a5df39b65ebc6d21ab3a8ae26b6ddfe35c14a396b7b1843a97fa41f01'),
 ('B4',71,342913,'621232e4ed20828871582f39204e2cd1e9bfaa2b','d1fdf14840f16cfc3e9a344935d44d51344180ae68c7e449b430c03fede0e12c'),
 ('C#4',61,342911,'9dc55cde0c0e952120317e7784aa634f70d1cc15','bd995c208e02db163e2ad7f1070ddbabfc79b5c8be75c62a67b6df178a762708'),
 ('C5',72,342919,'6d834c53563aa4fc2fb0afbba94a94bef2ab800f','6824d88fad4516148033846b250b0b3a69384a485de9d5af035641ca6372d193'),
 ('D4',62,342918,'f6b5a3b100c57265858bad0300aea9ae196bd80f','8599d6f33a1c6aafeb5b1209377c9dfa2f312ca908b0105dfdee144a6dcceb34'),
 ('D5',74,342921,'10dd7588ad7812de32b5a3580327e6acb226306f','55457ea0ca800637836fa9bda2e590868c38930fa0b95234e8b942764bf5cea0'),
 ('E4',64,342917,'6d7f78ddbdaa03001079eb72c771c9bcb9d8073c','eded99dae7e216fd9c880667a139d5f1ffe71b5aa4ecbf9ea75e8be96fd54da8'),
 ('F#4',66,342915,'6231669b63ac707ea761c36f16f1c9df669eb2f2','bc1a5069452e2eafefd89901877076e2f0b0f4d58c239e8f577fc7942d4f1ccc'),
 ('G4',67,342920,'b9bf7eeed834bf23bc4db94a3eedf68f75489f3f','1ef71079711b9413c3594c873d81917c0ce5729fa0e90e6976d6f7deec2ba899')]
CREDIT = 'Multi-sampled Hammered Dulcimer by iternetcone, https://freesound.org/people/iternetcone/packs/19445/ , CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ . Upstream decoded/trimmed and pitch-relabeled source WAVs by ferrosintesis; this acquisition copy is unchanged. No endorsement implied.'

def sha(data): return hashlib.sha256(data).hexdigest()
def git_hash(data): return hashlib.sha1(('blob %d\0' % len(data)).encode()+data).hexdigest()
def checked(data, blob, digest=None):
    if not data or len(data)>500_000 or git_hash(data)!=blob or (digest and sha(data)!=digest):
        raise ValueError('pinned input mismatch')
    return data

def fetch(path, blob, digest=None):
    with urllib.request.urlopen(ROOT+urllib.parse.quote(path),timeout=20) as response:
        data=response.read(500_001)
    return checked(data,blob,digest)

def wav_info(data):
    with wave.open(io.BytesIO(data),'rb') as w:
        n=w.getnframes(); ch=w.getnchannels(); rate=w.getframerate(); width=w.getsampwidth()
        if not (0<n<=rate*10 and ch in (1,2) and 22050<=rate<=96000 and width in (2,3,4)):
            raise ValueError('invalid WAV format')
        if len(w.readframes(n))!=n*ch*width: raise ValueError('truncated WAV')
    return dict(frames=n,rate=rate,channels=ch,sample_width=width)

def stage(out):
    if out.exists(): raise FileExistsError(out)
    lic=fetch(BASE+MANIFEST,'0d82c791e5a23464827b721ed97e2ef0f6fcf4c1','5de6b40b93943d6b29634aa0069710069aad6e8a07152d71f3e64e7083a2d36a')
    prov=fetch(PROV,'ec1a9bf22673d6f4cfaa98e4ca3760718fe51385')
    if b'Attribution 4.0' not in lic or b'iternetcone' not in lic or not all(str(s[2]).encode() in lic for s in SAMPLES):
        raise ValueError('licence evidence mismatch')
    files={MANIFEST:lic,'PROVENANCE.md':prov,'ATTRIBUTION.txt':(CREDIT+'\n').encode()}; notes=[]
    for label,key,sid,blob,digest in SAMPLES:
        name='dulcimer_'+label+'.wav'; data=fetch(BASE+name,blob,digest)
        notes.append(dict(file=name,key=key,source_id=sid,git_blob_sha=blob,sha256=digest,**wav_info(data))); files[name]=data
    if len(files)!=12 or sum(map(len,files.values()))>2_000_000: raise ValueError('unexpected payload')
    out.mkdir(parents=True,exist_ok=False)
    for name,data in files.items(): (out/name).write_bytes(data)
    receipt=dict(revision=REV,source=ROOT,license='CC-BY-4.0',attribution=CREDIT,notes=notes,files={name:dict(size=len(data),sha256=sha(data)) for name,data in files.items()})
    (out/'transport.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt))

if __name__=='__main__': stage(pathlib.Path(sys.argv[1]))
