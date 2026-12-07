"""Acquire exact public-domain concert harp subset, no project audio or secrets."""
import hashlib, json, pathlib, subprocess, sys, urllib.parse, urllib.request

REV = "c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e"
ROOT = "https://raw.githubusercontent.com/sgossner/VCSL/" + REV + "/"
PINS = {
  "LICENSE": [
    "0e259d42c996742e9e3cba14c677129b2c1b6311",
    7048
  ],
  "README.md": [
    "655eaa2be2a415dfa526bf6e7729aa40590ac0e8",
    4365
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_A4_f1.wav": [
    "ed7b3f241f62caa080fc208c95fd6e790cd172f7",
    2057694
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_A4_mf1.wav": [
    "acbece38a84e886cb5516e0f29d6ff5d38900fe1",
    2143618
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_C3_f2.wav": [
    "fcc9d395b347f7dbbaf345f51227c816cd3decea",
    2788402
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_C3_mf3.wav": [
    "2e2b9b2eeab0619e912418ecf9cfbd34623157d4",
    1886028
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_C5_f1.wav": [
    "81378311f0804bea313d7c13f8d80150701a1168",
    2238054
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_C5_mf1.wav": [
    "748b4b1366616972c2a22e81fc48a86178801c45",
    1237142
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_D4_f1.wav": [
    "ba6ae57b844023dc9834d5c8c7891fc68a3aabca",
    1992818
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_D4_mf1.wav": [
    "342eec5072e2c0a7fb7cb03b6f5b46d84ed6ac69",
    1921690
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_E5_f1.wav": [
    "df5dc574d2d25404589e97d33d3d82f9cc1ec35f",
    1728554
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_E5_mf1.wav": [
    "20675907d698db011d0c8bc72cf9af4e7a1ac971",
    1171586
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_F4_f1.wav": [
    "55109581efa288c4c5373b2ae36c903457ba8bf9",
    1873242
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_F4_mf1.wav": [
    "a1966639b165b623ac533270d616814cbc5389ef",
    1913498
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_G3_f1.wav": [
    "9b45404d803b9fbac1720fca5f9ecc8878deca63",
    2463842
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_G3_mf1.wav": [
    "a2f7fcc2bce81d039d9c0c529a94159f589f36e1",
    1806874
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_G5_f1.wav": [
    "ad30ffcb01ed26471576dcc0adf20ad8bd89489b",
    938866
  ],
  "Chordophones/Composite Chordophones/Concert Harp/KSHarp_G5_mf1.wav": [
    "8e3593345c95368ae9d74591c1046d21de6a8e60",
    1049778
  ]
}

def verify(data, sha, size):
    if len(data) != size or hashlib.sha1(("blob %d\0" % len(data)).encode() + data).hexdigest() != sha:
        raise ValueError("upstream blob identity mismatch")
    return data

def acquire(out):
    if out.exists():
        raise FileExistsError(out)
    if sum(v[1] for v in PINS.values()) > 35_000_000:
        raise ValueError("size cap")
    payload = {}
    for path, (sha, size) in PINS.items():
        with urllib.request.urlopen(ROOT + urllib.parse.quote(path), timeout=30) as response:
            data = verify(response.read(size+1), sha, size)
        if path.endswith(".wav"):
            if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
                raise ValueError("not a WAV")
            subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", "pipe:0", "-f", "null", "-"], input=data, check=True)
        payload[path] = data
    if b"CC0 1.0 Universal" not in payload["LICENSE"] or b"open CC0" not in payload["README.md"]:
        raise ValueError("license evidence mismatch")
    out.mkdir(parents=True, exist_ok=False)
    receipt = {}
    for path, data in payload.items():
        name = pathlib.PurePosixPath(path).name
        (out / name).write_bytes(data)
        receipt[name] = {"path": path, "sha256": hashlib.sha256(data).hexdigest(), "git_blob_sha": PINS[path][0], "bytes": len(data)}
    (out / "transport.json").write_text(json.dumps({"revision": REV, "license": "CC0-1.0", "source": ROOT, "files": receipt}, indent=2) + "\n")
    print("Verified", len(receipt), "public source members")

if __name__ == "__main__":
    acquire(pathlib.Path(sys.argv[1]))
