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


# Exact upstream contracts: Pedalboard v0.9.23 PatchedVST3PluginFormat,
# JUCE MemoryBlock (little-endian six-bit groups), Airwindows 317df39
# AWConsolidatedProcessor and JUCE 8.0.4 VST3 component private trailer.
import struct
import xml.etree.ElementTree as ET

PINNED_ASSET = 802650864
PINNED_SHA = "a8571d0fea8f993dc5647c99120cf86486c4bc3d94517902840a0c37b3817822"
PINNED_BINARY = "37b0be273111f55a0d597c4c96ba0dda8d5a83aa947a20e971bd0943fd700a85"
MAGIC = 0x21324356
ALPHABET = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"
MAX_STATE = 65536
EFFECTS = {"PurestDrive": ("Drive",), "Tape": ("Slam", "Bump")}

def decode_xml(data):
    if not 9 <= len(data) <= MAX_STATE:
        raise ValueError("state size")
    magic, n = struct.unpack_from("<II", data)
    if magic != MAGIC or not 0 < n < len(data)-8 or data[8+n] != 0:
        raise ValueError("unexpected JUCE XML framing")
    raw = data[8:8+n]
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("unexpected XML declarations")
    return ET.fromstring(raw), data[9+n:]

def encode_xml(root, trailer=b""):
    raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    data = struct.pack("<II", MAGIC, len(raw)) + raw + b"\0" + trailer
    if len(data) > MAX_STATE:
        raise ValueError("state too large")
    return data

def decode_block(s):
    n, sep, digits = s.partition(".")
    if not sep or not n.isdecimal() or len(n)>6:
        raise ValueError("invalid memory block")
    n = int(n)
    if not 0 < n <= MAX_STATE or len(digits) != (n*8+5)//6:
        raise ValueError("memory block size")
    v = 0
    for i, c in enumerate(digits):
        v |= ALPHABET.index(c) << (6*i)
    if v.bit_length() > n*8:
        raise ValueError("nonzero padding")
    return v.to_bytes(n, "little")

def encode_block(data):
    if not 0 < len(data) <= MAX_STATE:
        raise ValueError("memory block size")
    v = int.from_bytes(data, "little")
    return str(len(data)) + "." + "".join(ALPHABET[(v >> (6*i)) & 63] for i in range((len(data)*8+5)//6))

def state_parts(data):
    host, outer_trailer = decode_xml(data)
    nodes = host.findall("IComponent")
    if host.tag != "VST3PluginState" or outer_trailer or len(nodes) != 1:
        raise ValueError("unexpected host state")
    node = nodes[0]
    component = decode_block(node.text or "")
    inner, trailer = decode_xml(component)
    if inner.tag != "awconsolidated" or inner.get("streamingVersion") != "8524":
        raise ValueError("unexpected processor state")
    if trailer and not trailer.endswith(b"JUCEPrivateData"):
        raise ValueError("unknown component trailer")
    return host, node, inner, trailer

def make_state(data, name, values):
    if name not in EFFECTS or len(values) != len(EFFECTS[name]) or not all(0 <= v <= 1 for v in values):
        raise ValueError("invalid effect or normalized parameters")
    host, node, inner, trailer = state_parts(data)
    inner.set("currentProcessorName", name)
    for i in range(10):
        inner.set("awp_"+str(i), str(values[i] if i<len(values) else 0.0))
    node.text = encode_block(encode_xml(inner, trailer))
    result = encode_xml(host)
    _, _, check, tail = state_parts(result)
    assert check.get("currentProcessorName") == name and tail == trailer
    return result

def state_selftest():
    for data in (b"\0", b"\xff", b"\x01\x02\x03", bytes(range(256))):
        assert decode_block(encode_block(data)) == data
    assert encode_block(b"\x01") == "1.A."
    inner = ET.Element("awconsolidated", streamingVersion="8524", currentProcessorName="Original", inlev="0.501187", outlev="0.501187")
    host = ET.Element("VST3PluginState")
    tail = b"\0"*8 + b"fixtureJUCEPrivateData"
    ET.SubElement(host, "IComponent").text = encode_block(encode_xml(inner, tail))
    ET.SubElement(host, "IEditController").text = "opaque"
    original = encode_xml(host)
    result = make_state(original, "Tape", (.55, .35))
    outer, _, changed, newtail = state_parts(result)
    assert newtail == tail and outer.findtext("IEditController") == "opaque"
    assert changed.get("awp_0") == "0.55" and changed.get("awp_1") == "0.35"
    assert changed.get("inlev") == inner.get("inlev")
    for bad in (b"bad", original[:-1], encode_xml(ET.Element("wrong"))):
        try:
            make_state(bad, "Tape", (.5,.5))
        except (ValueError, ET.ParseError):
            pass
        else:
            raise AssertionError("malformed state accepted")

def named_probe(bundle, x, fs):
    import numpy as np
    import pedalboard
    def rms(a):
        return float(np.sqrt(np.mean(np.square(a, dtype=np.float64))))
    def render(name, values, signal):
        p = pedalboard.load_plugin(str(bundle))
        baseline = bytes(p.raw_state)
        proposed = make_state(baseline, name, values)
        p.raw_state = proposed
        def verify_state():
            _, _, state, _ = state_parts(bytes(p.raw_state))
            assert state.get("currentProcessorName") == name, "named effect readback failed"
            actual = [float(state.get("awp_"+str(i))) for i in range(len(values))]
            assert all(abs(a-b)<1e-5 for a,b in zip(actual,values)), (name, actual, values)
            return actual
        verify_state()
        y = p.process(signal.copy(), fs, buffer_size=512, reset=False)
        actual = verify_state()
        assert y.shape == signal.shape and np.isfinite(y).all()
        peak = float(np.max(np.abs(y)))
        assert 0 < peak < 1 and rms(y)>1e-5
        return y, {"effect":name,"parameter_labels_upstream":EFFECTS[name],"requested":values,"readback":actual,"peak":peak,"rms":rms(y),"delta_from_input_rms":rms(y-signal),"state_sha256":hashlib.sha256(bytes(p.raw_state)).hexdigest()}
    # Synthetic signal scaled for meaningful nonlinear response, not a musical or listening verdict.
    x = np.asarray(x / np.max(np.abs(x)) * .65, dtype=np.float32)
    a0, a = render("PurestDrive", (0.0,), x)
    a1, b = render("PurestDrive", (.85,), x)
    t0, c = render("Tape", (.35,.20), x)
    t1, d = render("Tape", (.65,.65), x)
    drive_delta, tape_delta = rms(a1-a0), rms(t1-t0)
    assert rms(a0-x) < 1e-4, "PurestDrive zero-drive control not transparent"
    assert min(drive_delta, tape_delta, rms(a1-t1)) > 1e-4, "named effect response not distinguished"
    # Conservative serial chain; use fresh instances for reproducible independent state.
    first, e = render("PurestDrive", (.65,), x*.60)
    last, f = render("Tape", (.53,.30), first)
    assert rms(last-first)>1e-4
    return {"status":"PASS","effects":[a,b,c,d],"drive_parameter_delta_rms":drive_delta,"tape_parameter_delta_rms":tape_delta,"different_effect_delta_rms":rms(a1-t1),"serial_chain":[e,f],"chain_output_delta_rms":rms(last-x*.60),"input":"synthetic only","listening":"NOT_RUN"}


def run(output):
    import numpy as np
    import pedalboard
    state_selftest()
    release = json.loads(fetch(API, 2 * 1024 * 1024))
    asset = resolve(release)
    if asset['id'] != PINNED_ASSET or asset['digest'] != 'sha256:' + PINNED_SHA:
        raise RuntimeError('C39 requires exact C38 release; requalify changed upstream')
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
        assert record["binary_sha256"] == PINNED_BINARY
        record["named_effect_qualification"] = named_probe(bundle, x, fs)
    (output / "qualification.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2), flush=True)

if __name__ == "__main__":
    run(pathlib.Path(sys.argv[1]))
