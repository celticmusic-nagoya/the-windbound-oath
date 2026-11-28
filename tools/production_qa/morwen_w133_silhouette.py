"""W133 (Claude): crown-protrusion check between the exact W108 state and a hair candidate.

Read-only. For one camera view captured before editing (base) and after reopen (candidate),
both outside the hair editor (no guide/selection overlays): estimate a similarity transform
from the torso silhouette (scale search + centroid), map the candidate silhouette into the
base frame and measure how far it rises above the base head-top contour.
2D silhouette proxy only: it detects hair standing above the existing outline in that view,
it does not measure 3D distance to the scalp.

  compare BASE.png CAND.png VIEW OUT.json   (exit 3 if protrusion exceeds the limit)
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

LIMIT_PX = 2.0          # max rise above the base outline (base-frame px)
NECK_FRACTION = 0.42    # head band = top 42% of the silhouette above the torso box


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def silhouette(path):
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.int16)
    if a.shape[:2] != (768, 1024):
        raise ValueError("screen resolution")
    bg = np.median(a[195:206, 400:650].reshape(-1, 3), axis=0)
    m = np.abs(a - bg).max(2) > 18
    view = np.zeros_like(m)
    view[180:685, 360:700] = True
    return m & view


def torso_box(m):
    ys, xs = np.nonzero(m)
    top, bottom = ys.min(), ys.max()
    return top, bottom


def best_transform(base, cand):
    """Scale k and translation mapping candidate px -> base px, from the lower silhouette."""
    def band(m):
        top, bottom = torso_box(m)
        y0 = int(top + 0.45 * (bottom - top))
        b = m.copy()
        b[:y0] = False
        return b, top
    bb, btop = band(base)
    cb, ctop = band(cand)
    by, bx = np.nonzero(bb)
    cy, cx = np.nonzero(cb)
    bc = np.array([bx.mean(), by.mean()])
    cc = np.array([cx.mean(), cy.mean()])
    best = None
    bset = bb
    for k in np.arange(0.70, 1.4001, 0.005):
        X = np.rint(bc[0] + (cx - cc[0]) * k).astype(int)
        Y = np.rint(bc[1] + (cy - cc[1]) * k).astype(int)
        ok = (X >= 0) & (X < 1024) & (Y >= 0) & (Y < 768)
        m = np.zeros_like(bset)
        m[Y[ok], X[ok]] = True
        inter = (m & bset).sum()
        iou = inter / max(1, (m | bset).sum())
        if best is None or iou > best[0]:
            best = (float(iou), float(k))
    return best[1], bc, cc, best[0]


def compare(base_png, cand_png, view, out):
    base, cand = silhouette(base_png), silhouette(cand_png)
    k, bc, cc, iou = best_transform(base, cand)
    cy, cx = np.nonzero(cand)
    X = np.rint(bc[0] + (cx - cc[0]) * k).astype(int)
    Y = np.rint(bc[1] + (cy - cc[1]) * k).astype(int)
    ok = (X >= 0) & (X < 1024) & (Y >= 0) & (Y < 768)
    mapped = np.zeros_like(base)
    mapped[Y[ok], X[ok]] = True
    top, bottom = torso_box(base)
    head_bottom = int(top + NECK_FRACTION * (bottom - top) * 0.5)
    rise = []
    cols = np.nonzero(base[top:head_bottom].any(0) | mapped[top:head_bottom].any(0))[0]
    for x in cols:
        b = np.nonzero(base[:head_bottom, x])[0]
        c = np.nonzero(mapped[:head_bottom, x])[0]
        if len(c) == 0:
            continue
        btop = b.min() if len(b) else head_bottom
        rise.append((float(btop - c.min()), int(x)))
    rise.sort(reverse=True)
    worst = rise[0][0] if rise else 0.0
    # 1 px uncertainty from nearest-pixel mapping; require alignment quality
    verdict = "HOLD_ALIGNMENT" if iou < 0.90 else ("PASS" if worst + 1.0 <= LIMIT_PX else ("PROTRUDES" if worst - 1.0 > LIMIT_PX else "HOLD"))
    res = dict(schema="morwen_w133_crown_protrusion", view=view, base_sha256=sha(base_png), candidate_sha256=sha(cand_png),
               scale_candidate_to_base=round(k, 4), torso_iou=round(iou, 4), head_band_px=[int(top), head_bottom],
               worst_rise_px=worst, worst_columns=[c for _, c in rise[:5]], limit_px=LIMIT_PX, verdict=verdict,
               limitation="2D outline rise in one view; not a 3D scalp distance")
    with Path(out).open("x") as f:
        json.dump(res, f, indent=2)
    print(view, verdict, round(worst, 1), round(iou, 3))
    return verdict


def main(argv):
    cmd, *a = argv
    if cmd != "compare":
        raise SystemExit(2)
    v = compare(*a)
    if v == "PROTRUDES":
        raise SystemExit(3)


if __name__ == "__main__":
    main(sys.argv[1:])
