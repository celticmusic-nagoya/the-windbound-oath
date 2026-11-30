"""Synthetic-only official Airwindows VST3 qualification; no project audio or secrets."""
import hashlib
import json
import pathlib
import re
import stat
import sys
import tempfile
import urllib.request
import zipfile

REPO = "baconpaul/airwin2rack"
API = f"https://api.github.com/repos/{REPO}/releases/tags/DAWPlugin"
MAX_ARCHIVE = 64 * 1024 * 1024
MAX_EXPANDED = 256 * 1024 * 1024
PATTERN = re.compile(r"AirwindowsConsolidated-\d{4}-\d{2}-\d{2}-[0-9a-f]{7,40}-Linux\.zip\Z")

def fetch(url, max_bytes):
    request = urllib.request.Request(url, headers={"User-Agent": "TWO-audio-qualification", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise RuntimeError("download exceeds bound")
    return data

def resolve(release):
    if release["tag_name"] != "DAWPlugin" or release["draft"] or release["prerelease"]:
        raise RuntimeError("not the official stable DAW release")
    choices = [a for a in release["assets"] if PATTERN.fullmatch(a["name"])]
    if len(choices) != 1:
        raise RuntimeError("ambiguous or absent Linux release")
    a = choices[0]
    digest = a.get("digest") or ""
    expected = f"https://github.com/{REPO}/releases/download/DAWPlugin/{a['name']}"
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest) or a["browser_download_url"] != expected:
        raise RuntimeError("no publisher digest or unexpected URL")
    if not 0 < a["size"] <= MAX_ARCHIVE or a["state"] != "uploaded":
        raise RuntimeError("unexpected asset size or state")
    return a

def unpack_bundle(blob, directory):
    import io
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        members = z.infolist()
        if len(members) > 2000 or sum(x.file_size for x in members) > MAX_EXPANDED:
            raise RuntimeError("archive expansion bound exceeded")
        if z.testzip() is not None:
            raise RuntimeError("archive CRC failed")
        for entry in members:
            p = pathlib.PurePosixPath(entry.filename)
            if p.is_absolute() or ".." in p.parts or "\\" in entry.filename or stat.S_ISLNK(entry.external_attr >> 16):
                raise RuntimeError("unsafe ZIP path or link")
            if not any(part.endswith(".vst3") for part in p.parts):
                continue
            target = directory.joinpath(*p.parts)
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(entry))
                target.chmod(0o755 if target.suffix == ".so" else 0o644)
    bundles = list(directory.rglob("*.vst3"))
    if len(bundles) != 1 or not bundles[0].is_dir():
        raise RuntimeError("ambiguous VST3 bundle")
    binary = list(bundles[0].glob("Contents/x86_64-linux/*.so"))
    if len(binary) != 1 or binary[0].read_bytes()[:4] != b"\x7fELF":
        raise RuntimeError("no x86_64 Linux VST3 ELF")
    return bundles[0], binary[0]

def run(output):
    import numpy as np
    import pedalboard
    release = json.loads(fetch(API, 2 * 1024 * 1024))
    asset = resolve(release)
    blob = fetch(asset["browser_download_url"], MAX_ARCHIVE)
    digest = hashlib.sha256(blob).hexdigest()
    if len(blob) != asset["size"] or "sha256:" + digest != asset["digest"]:
        raise RuntimeError("official asset byte integrity mismatch")
    output.mkdir(parents=True, exist_ok=True)
    record = {"asset_id": asset["id"], "release_id": release["id"], "asset_name": asset["name"], "asset_sha256": digest, "asset_size": len(blob), "publisher_digest_verified": True, "pedalboard": pedalboard.__version__, "numpy": np.__version__, "synthetic_only": True}
    print(json.dumps(record), flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        bundle, binary = unpack_bundle(blob, pathlib.Path(tmp))
        record["binary_sha256"] = hashlib.sha256(binary.read_bytes()).hexdigest()
        plugin = pedalboard.load_plugin(str(bundle))
        fs = 48000
        t = np.arange(fs * 2, dtype=np.float64) / fs
        x = np.asarray([.32*np.sin(2*np.pi*440*t)+.08*np.sin(2*np.pi*660*t), .28*np.sin(2*np.pi*440*t)+.07*np.sin(2*np.pi*880*t)], dtype=np.float32)
        def render():
            y = plugin.process(x.copy(), fs, buffer_size=512, reset=True)
            assert y.shape == x.shape and np.isfinite(y).all()
            assert float(np.max(np.abs(y))) < 1 and float(np.sqrt(np.mean(y*y))) > 1e-5
            return y
        y = render()
        record.update({"plugin_name": str(plugin.name), "parameters": {k: str(v)[:250] for k,v in plugin.parameters.items()}, "frames": y.shape[1], "channels": y.shape[0], "sample_rate": fs, "peak": float(np.max(np.abs(y))), "output_rms": float(np.sqrt(np.mean(y*y))), "default_delta_rms": float(np.sqrt(np.mean((x-y)**2))), "load_process_pass": True})
        # Separate parameter automation from loading. Do not call an unnamed parameter a named algorithm.
        changes = []
        for name, param in list(plugin.parameters.items())[:32]:
            try:
                old = float(param.raw_value)
                if not 0 <= old <= 1:
                    continue
                target = 0.75 if old < 0.5 else 0.25
                param.raw_value = target
                actual = float(param.raw_value)
                z = render()
                delta = float(np.sqrt(np.mean((z-y)**2)))
                changes.append({"name": name, "old": old, "requested": target, "actual": actual, "delta_rms": delta})
            except Exception as exc:
                changes.append({"name": name, "error": type(exc).__name__})
            finally:
                try:
                    param.raw_value = old
                except Exception:
                    pass
        record["parameter_probes"] = changes
        record["audible_parameter_effect_proven"] = any(c.get("delta_rms", 0)>1e-4 and abs(c.get("actual",0)-c.get("old",0))>1e-4 for c in changes)
        record["named_effect_qualification"] = "NOT_RUN"
    (output / "qualification.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2), flush=True)

if __name__ == "__main__":
    run(pathlib.Path(sys.argv[1]))
