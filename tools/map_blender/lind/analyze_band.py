"""Attribute dark vertical bands in a camera view to material / orientation / cast shadow / cavity.
Usage: analyze_band.py DIAG_DIR CAMERA [--objects PREFIX ...]"""
import json, sys, statistics as st
from collections import Counter
from pathlib import Path
try:
    from PIL import Image
except ImportError:  # inside Blender's Python: read PNG luminance through bpy
    Image = None


def load_l(path):
    if Image is not None:
        im = Image.open(path).convert("L")
        return im.size, im.getpixel
    import bpy
    img = bpy.data.images.load(str(path))
    w, h = img.size
    px = list(img.pixels)
    def get(xy):
        x, y = xy
        k = ((h - 1 - y) * w + x) * 4
        return int(255 * (0.299 * px[k] + 0.587 * px[k + 1] + 0.114 * px[k + 2]))
    return (w, h), get

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
d, cam = Path(args[0]), args[1]
R = json.loads((d / f"{cam}_rays.json").read_text())
rep = json.loads((d / "report.json").read_text())
gw, gh = R["grid"]
modes = ("full", "clay_light", "clay_uniform", "clay_noshadow")
ims = {m: load_l(d / f"{cam}_{m}.png") for m in modes}
W, H = ims["full"][0]
sx, sy = W / gw, H / gh
key = max(range(len(rep["suns"])), key=lambda k: rep["suns"][k]["strength"])
rock = ("CJ_", "LIND_CLIFF_R2_Cape", "LIND_CLIFF_R3_Wing", "LIND_CLIFF_R1_Cape", "LIND_CLIFF_R4_Shore_Ledges")
px = {}
for i, j, ob, depth, nx, ny, nz, per in R["rows"]:
    if ob.startswith(rock) and abs(nz) < 0.85:  # steep faces only
        xy = (int((i + .5) * sx), int((j + .5) * sy))
        px[(i, j)] = dict(ob=ob, depth=depth, n=(nx, ny, nz), ndl=per[key][0], occ=per[key][1],
                          lum={m: ims[m][1](xy) for m in modes})
cols = {}
for (i, j), p in px.items():
    cols.setdefault(i, []).append(p)
med = {i: st.median(p["lum"]["full"] for p in v) for i, v in cols.items() if len(v) >= 6}
band, ref = [], []
for i, m in med.items():
    nb = [med[k] for k in range(i - 12, i + 13) if k in med and abs(k - i) > 3]
    if len(nb) < 8:
        continue
    ratio = m / max(1e-6, st.median(nb))
    (band if ratio < 0.72 else ref if ratio > 0.9 else []).append(i)
runs, cur = [], []
for i in sorted(band):
    if cur and i != cur[-1] + 1:
        runs.append(cur); cur = []
    cur.append(i)
if cur:
    runs.append(cur)
runs = [r for r in runs if len(r) >= 2]


def summary(pixels):
    if not pixels:
        return None
    out = {m: round(st.mean(p["lum"][m] for p in pixels), 1) for m in modes}
    out["n"] = len(pixels)
    out["ndl_key_mean"] = round(st.mean(p["ndl"] for p in pixels), 3)
    out["facing_away_frac"] = round(sum(p["ndl"] <= 0 for p in pixels) / len(pixels), 3)
    out["shadowed_frac"] = round(sum(bool(p["occ"]) for p in pixels) / len(pixels), 3)
    out["occluders"] = Counter(p["occ"] for p in pixels if p["occ"]).most_common(4)
    out["objects"] = Counter(p["ob"] for p in pixels).most_common(4)
    out["depth_median"] = round(st.median(p["depth"] for p in pixels), 1)
    return out


res = {"camera": cam, "key_sun": rep["suns"][key]["name"], "grid": [gw, gh], "band_runs": []}
for r in runs:
    bp = [p for i in r for p in cols[i]]
    nb = [p for i in ref if min(abs(i - r[0]), abs(i - r[-1])) <= 14 for p in cols[i]]
    b, n = summary(bp), summary(nb)
    # ratio per mode: band/neighbour. <0.8 in clay => geometry/light, not material
    ratio = {m: round(b[m] / max(1e-6, n[m]), 3) for m in modes} if n else None
    res["band_runs"].append({"grid_cols": [r[0], r[-1]], "image_x": [int(r[0] * sx), int((r[-1] + 1) * sx)],
                             "band": b, "neighbour": n, "band_to_neighbour": ratio})
print(json.dumps(res, indent=1))
