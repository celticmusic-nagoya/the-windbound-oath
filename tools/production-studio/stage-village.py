"""Stage existing commit-pinned village render images, never native sources."""
import hashlib, json, pathlib, subprocess, os
ROOT=pathlib.Path(os.environ["RUNNER_TEMP"])/"studio-site"
REPO=os.environ["GITHUB_REPOSITORY"]
SOURCES=[
(355,"d477176179af046db7ef86f3bdf8bbe92e47b1d2","assets/candidates/LIND-HOME-01/aidan_house_f9_c01","aidan-house-f9-c01",["front_three_quarter.png","rear_three_quarter.png","closeup_masonry_roof.png","interior_bedside.png","game_27deg.png","game/game_48px.png","game/game_48px_on_ground.png","game/game_48px_on_ground_x8_nearest.png","game/game_96px.png","game/game_96px_on_ground.png","game/game_96px_on_ground_x4_nearest.png"]),
(356,"f54a6856494d2cd5ad5124cf85b02981e05c8b63","assets/candidates/LIND-BUILD-01/lind_bld_kit_v1_c01","village-building-kit-c01",["lineup_peaceful_game27.png"]+[f"{kind}_{state}_game27.png" for kind in ["house_a","house_b","house_c","inn","shop","storage"] for state in ["peaceful","burning"]])]
def stage():
    manifest=ROOT/"gallery-manifest.json"
    data=json.loads(manifest.read_text())
    total=0
    for pr,head,base,stage_name,names in SOURCES:
        subprocess.run(["git","fetch","--no-tags","--depth=1","origin",head],check=True)
        for i,name in enumerate(names):
            path=base+"/"+name
            endpoint=f"repos/{REPO}/contents/{path}?ref={head}"
            meta=json.loads(subprocess.check_output(["gh","api",endpoint]))
            assert meta["type"]=="file" and 0<meta["size"]<=8*1024*1024
            raw=subprocess.check_output(["git","show",head+":"+path])
            assert len(raw)==meta["size"] and raw.startswith(b"\x89PNG\r\n\x1a\n")
            assert hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==meta["sha"]
            total+=len(raw)
            assert total<=128*1024*1024
            sha=hashlib.sha256(raw).hexdigest()
            dest="published/"+sha+".png"
            (ROOT/dest).write_bytes(raw)
            data["entries"].append(dict(name=name,path=dest,sha256=sha,bytes=len(raw),head=head,category="village",stage=stage_name,cover=i==0,qa="NOT_RUN",adoption="UNDETERMINED",source_type="git",source_path=path,source_pr=pr,source_blob=meta["sha"]))
    # Exact local producer thumbnail intake via the existing publication gate.
    local_sources = json.loads("[{\"name\":\"inn_stair_floor_thumbnail.png\",\"blob\":\"cf4d9157d6f0a1eec4ffd5e4de3d8d5db2a65ef9\",\"sha256\":\"bdae14dde0177ad04c549a4d6293520af110dcd6e392c6a56bac785874391440\",\"bytes\":4437,\"pr\":364,\"category\":\"village\",\"stage\":\"宿屋階段・上階床統合 / 形状確認サムネイル・G2 HOLD・未採用\",\"head\":\"981fdb13df06fae521706c3f28503864c8c67867\",\"source_path\":\"tools/production-studio/review-inbox/20261130/inn_stair_floor_thumbnail.png\",\"review_ref\":\"https://github.com/celticmusic-nagoya/the-windbound-oath/blob/59719df9499a97ad6a82c758ea936a9c0ae9f59a/AGENTS.md#director-approved-studio-work-in-progress-publication-2026-11-26\"},{\"name\":\"cliff_v5_offshore_thumbnail.png\",\"blob\":\"659dd7c6184109f51c18a4a2c3a131b892dabd0d\",\"sha256\":\"04ccf7917de5504993e42d652e0b98e64dd1431d74444d5a176ea3118a645182\",\"bytes\":3436,\"pr\":421,\"category\":\"cliff\",\"stage\":\"旧V5沖合地形・岩配置 / 形状確認サムネイル・G2 HOLD・未採用\",\"head\":\"981fdb13df06fae521706c3f28503864c8c67867\",\"source_path\":\"tools/production-studio/review-inbox/20261130/cliff_v5_offshore_thumbnail.png\",\"review_ref\":\"https://github.com/celticmusic-nagoya/the-windbound-oath/blob/59719df9499a97ad6a82c758ea936a9c0ae9f59a/AGENTS.md#director-approved-studio-work-in-progress-publication-2026-11-26\"}]")
    for head in sorted({row["head"] for row in local_sources}):
        subprocess.run(["git","fetch","--no-tags","--depth=1","origin",head],check=True)
    for row in local_sources:
        path,head=row["source_path"],row["head"]
        meta=json.loads(subprocess.check_output(["gh","api",f"repos/{REPO}/contents/{path}?ref={head}"]))
        if meta.get("type")!="file" or meta.get("sha")!=row["blob"] or meta.get("size")!=row["bytes"]:
            raise ValueError("local review source metadata mismatch")
        raw=subprocess.check_output(["git","show",head+":"+path])
        sha=hashlib.sha256(raw).hexdigest()
        if len(raw)!=row["bytes"] or raw[:8]!=bytes.fromhex("89504e470d0a1a0a") or sha!=row["sha256"] or hashlib.sha1(f"blob {len(raw)}".encode()+bytes([0])+raw).hexdigest()!=row["blob"]:
            raise ValueError("local review image byte mismatch")
        total+=len(raw)
        if total>128*1024*1024 or any(e["sha256"]==sha for e in data["entries"]):
            raise ValueError("local review budget or duplicate")
        dest="published/"+sha+".png"
        (ROOT/dest).write_bytes(raw)
        data["entries"].append(dict(name=row["name"],path=dest,sha256=sha,bytes=len(raw),head=head,category=row["category"],stage=row["stage"],cover=True,qa="NOT_RUN",adoption="UNDETERMINED",source_type="git",source_path=path,source_pr=row["pr"],source_blob=row["blob"],review_ref=row["review_ref"],entry_pin_verified=True))
    manifest.write_text(json.dumps(data,ensure_ascii=False,indent=2))
if __name__=="__main__":stage()
