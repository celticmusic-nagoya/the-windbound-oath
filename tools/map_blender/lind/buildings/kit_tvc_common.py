"""Shared pinned CC0 texture provisioning for kit TVC exporters (same bytes as kit_wall_tvc_export.py)."""
import hashlib,json,math,os,struct,sys,urllib.request
from pathlib import Path
HERE=Path(__file__).resolve().parent
KIT_TEX={"yellow_stone_wall_diff_1k.png":"2100bac0e46a9f7924d61227210e5c9345db61e7ac2c97fc06d7faa2825dcc99",
         "yellow_stone_wall_rough_1k.png":"46cf0d1b5ee6b763c73643284253bceb2025cdbe8d612499ad02dca7653f2ffc",
         "yellow_stone_wall_nor_gl_1k.png":"bb5ac423049296a0329609cafa739dd78417111341f700d0da01c4b90f973876"}
OTHER={"rock_boulder_dry_diff_1k.jpg":"20f653a42fb24f42aa40641663070d578678da49af18cc1049dbdd4ed8679f3c",
       "rock_boulder_dry_nor_gl_1k.jpg":"5915fea28a97357c78a04fb31c2516f1f7ed1b3a9cef4ae25aa93e4655e6c595",
       "rock_boulder_dry_rough_1k.jpg":"cc5229dd6bbdc4e817cb647e60242224b8e4f0237473ac018861ea243f2e8130",
       "rough_wood_diff_1k.jpg":"abc46d8e3163d911220f4ec3a4043b68d2b0c6d750513f80871211acfefb2a98",
       "rough_wood_nor_gl_1k.jpg":"3d1c6f098b66d93e52071b41834dd14a424d8cd2f7c4130c62dc062acfa65011",
       "rough_wood_rough_1k.jpg":"4e9ea9962a7e8b69057937e6723c4b0134b949c1ee5cdb5f3687a54113027b09",
       "weathered_brown_planks_diff_1k.jpg":"94833feda44e025a9139f7b5723ea84e4f0258d3b54939a79e1013c133085e29",
       "weathered_brown_planks_nor_gl_1k.jpg":"8d38f02f121c0e58eaedc19cd668faea21381ae3ff4d5332cd90de75e6683393",
       "weathered_brown_planks_rough_1k.jpg":"b80c45969d8299ca5f21de969f0269138a5e3e78e51fc911af809683d99c5bc9"}
def fetch(TEX,url,name,sha):
    with urllib.request.urlopen(url,timeout=60) as r:data=r.read(20*1024*1024+1)
    assert hashlib.sha256(data).hexdigest()==sha,("TEXTURE_SHA_MISMATCH",name);(TEX/name).write_bytes(data);return dict(name=name,sha256=sha,bytes=len(data))
def provision(TEX):
    """Download pinned CC0 textures into TEX (must be set as LIND_BUILD_TEX before importing the kit)."""
    TEX.mkdir(parents=True,exist_ok=False)
    rows=[fetch(TEX,"https://dl.polyhaven.org/file/ph-assets/Textures/png/1k/yellow_stone_wall/"+n,n,s) for n,s in KIT_TEX.items()]
    for n,s in OTHER.items():
        a=n.split("_diff_")[0] if "_diff_" in n else n.split("_nor_gl_")[0] if "_nor_gl_" in n else n.split("_rough_")[0]
        rows.append(fetch(TEX,"https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/%s/%s"%(a,n),n,s))
    return rows
