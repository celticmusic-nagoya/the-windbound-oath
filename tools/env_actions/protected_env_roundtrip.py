"""Synthetic native data only: actual Blender and private-format binreg roundtrip in a runner-local bare repo.
No real private repo, credentials, or external transport.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import protected_env as p
import protected_env_worker as worker
import twoput as br

def command(*a):
    subprocess.run([str(x) for x in a], check=True, timeout=120)

def run(blender, work):
    work.mkdir(parents=True, exist_ok=False)
    env_keys=("GIT_AUTHOR_NAME","GIT_COMMITTER_NAME","GIT_AUTHOR_EMAIL","GIT_COMMITTER_EMAIL")
    for k in env_keys:
        os.environ[k]="QA" if k.endswith("NAME") else "qa@example.invalid"
    # Explicit local-only transport. Remove tokens; forbid network Git transports.
    for k in list(os.environ):
        if k in ("GH_TOKEN","GITHUB_TOKEN","TWO_CHECKPOINT_TOKEN","TWO_CHECKPOINT_WRITE_TOKEN") or k.startswith("GIT_CONFIG_"):
            os.environ.pop(k,None)
    os.environ["GIT_ALLOW_PROTOCOL"]="file"
    remote=work/"fixture-vault.git"
    command("git","init","--bare","-q",remote)
    # The local bare fixture deliberately uses a full fetch: newer Git rejects
    # absolute paths as promisor remote names during filtered one-shot fetches.
    command("git","--git-dir",remote,"config","uploadpack.allowFilter","false")
    remote_url=remote.as_uri()
    seed=work/"seed"; command("git","init","-q","-b","main",seed)
    (seed/"README").write_text("synthetic fixture only\n")
    p.git(seed,"add","README");p.git(seed,"commit","-qm","fixture base")
    p.git(seed,"push",str(remote),"HEAD:refs/heads/main")
    native=work/"native";native.mkdir()
    script=Path(__file__).with_name("protected_env_fixture.py")
    def b(mode,source,target):
        command(blender,"-b","--factory-startup","--disable-autoexec","--python-exit-code","1",
                "--python",script,"--",mode,source,target)
    src=native/"source.blend"
    b("seed",src,src)
    n,sha,blob=p.digest(src)
    gh=SimpleNamespace(repo=p.VAULT)
    commit,_=br.commit_items(gh,"git","main","fixture/source",
                             [("production/fixture/source.blend",str(src))],"synthetic source",remote=remote_url)
    p.need(commit,"FIXTURE_SOURCE_COMMIT")
    reader=work/"reader";command("git","init","-q",reader)
    p.git(reader,"fetch","-q",remote_url,commit)
    route = native / "inventory-route"
    restore_dir = route / "work"
    restore_dir.mkdir(parents=True)
    for name in ("out", "home", "logs"):
        (route / name).mkdir()
    restored = restore_dir / "source.blend"
    p.restore(reader,commit,"production/fixture/source.blend",blob,sha,restored)
    checker = restore_dir / "operation.py"
    shutil.copyfile(Path(__file__).with_name("protected_env_native.py"), checker)
    inventory_path = route / "out/inventory.json"
    invocation = [str(blender), "-b", str(restored), "--factory-startup", "--disable-autoexec",
                  "--python-exit-code", "1", "--python", str(checker), "--", "inventory", str(inventory_path)]
    rejected = subprocess.run([*invocation, "0" * 64], capture_output=True, text=True, timeout=120)
    p.need(rejected.returncode != 0 and "SOURCE_SHA" in rejected.stderr
           and not inventory_path.exists(), "INVENTORY_WRONG_SHA_ACCEPTED")
    def native_callback(args, label):
        p.need(label == "inventory" and args == [restored, "--python", checker, "--",
               "inventory", inventory_path, sha], "INVENTORY_INVOCATION")
        command(*invocation, sha)

    profile_pin = {"source": {"sha256": sha}}
    ready = {"readiness_request": {"source_sha256": sha}, "script_blob": p.digest(checker)[2]}
    for bad, code in ((dict(ready, script_blob="0"*40), "INVENTORY_CHECKER_DRIFT"),
                      (dict(ready, readiness_request={"source_sha256": "0"*64}), "INVENTORY_SOURCE_DRIFT")):
        try:
            worker.cliff_inventory(route, profile_pin, bad, native_callback, "1")
        except ValueError as exc:
            p.need(str(exc) == code and not inventory_path.exists(), "INVENTORY_NEGATIVE_RESULT")
        else:
            raise AssertionError("unsafe discovery accepted")
    reviewed = dict(ready, operation="cliff-inventory", owner_pr=421, asset_id="LIND-CLIFF",
                    owner_head="a"*40, approval_ref="https://github.com/example/synthetic-fixture",
                    enabled=True, writer_migrated=True, independent_review=True,
                    dest_branch="fixture/results", dest_prefix="production/fixture/results")
    profile = {key: reviewed[key] for key in ("operation", "owner_pr", "asset_id", "owner_head", "approval_ref")}
    profile["source"] = {"repo": p.VAULT, "commit": commit, "blob": blob,
                         "path": "production/fixture/source.blend", "sha256": sha}
    profile["outputs"] = {"repo": p.VAULT, "public_artifact": False,
                          "branch": reviewed["dest_branch"], "prefix": reviewed["dest_prefix"]}
    profile_bytes = json.dumps(profile).encode()
    reviewed["profile_sha256"] = hashlib.sha256(profile_bytes).hexdigest()
    (route / "profile.json").write_bytes(profile_bytes)
    # The fixture uses exact local Git bytes and the real isolated native stage.
    # Only the trusted-main/event/CAS state is substituted.
    with patch.object(worker, "state", return_value=({}, reviewed, {})), patch.dict(os.environ, {"GITHUB_RUN_ID": "1"}):
        worker.native(route, blender)
    p.need((route / "logs/inventory.txt").is_file(), "INVENTORY_OFFLINE_LOG_MISSING")
    print("CLIFF_INVENTORY_OFFLINE_NATIVE_PASS")
    milestone = json.loads((route / "out/milestone.json").read_text())
    p.need(milestone == {"state": "INVENTORY_ONLY_NOT_PREFLIGHT", "source_sha256": sha, "run_id": "1"},
           "INVENTORY_MILESTONE")
    print("CLIFF_INVENTORY_WORKER_PASS source and checker pins, private-format output allowlist")
    inventory = json.loads(inventory_path.read_text())
    p.need(inventory["status"] == "INVENTORY_ONLY_NOT_PREFLIGHT" and inventory["source_sha256"] == sha
           and inventory["external_image_paths"] == ["//synthetic-missing-texture.png"]
           and inventory["unclassified_paths"] == ["//synthetic-missing-audio.wav"]
           and inventory["holds"] == ["UNCLASSIFIED_BLEND_PATHS"]
           and p.digest(restored) == (n, sha, blob), "INVENTORY_FIXTURE_RESULT")
    original_inventory = inventory_path.read_bytes()
    overwrite = subprocess.run([*invocation, sha], capture_output=True, text=True, timeout=120)
    p.need(overwrite.returncode != 0 and "FileExistsError" in overwrite.stderr
           and inventory_path.read_bytes() == original_inventory, "INVENTORY_OVERWRITE")
    print("NATIVE_DEPENDENCY_INVENTORY_PASS restored SHA, image/audio classification, wrong SHA and overwrite rejected")
    out=work/"out";out.mkdir()
    candidate=out/"candidate.blend"
    b("edit",restored,candidate)
    p.need(p.digest(restored)==(n,sha,blob),"RESTORED_SOURCE_CHANGED")
    p.need(p.digest(candidate)[1]!=sha,"NO_NATIVE_DELTA")
    b("verify",candidate,candidate)
    (out/"qa.json").write_text(json.dumps({"source_sha256":sha,
        "candidate_sha256":p.digest(candidate)[1],"native_edit_reopen":"PASS","scope":"SYNTHETIC_ONLY","dependency_inventory":inventory,"dependency_milestone":milestone}))
    profile={"approval_ref":"https://github.com/example/synthetic-fixture",
        "outputs":{"branch":"fixture/results","prefix":"production/fixture/results"}}
    req=p.private_request(profile,out,"1")
    rid,rpath=br.receipt_path(req)
    receipt=br.make_receipt(req,rid,"git",p.VAULT,"private")
    items=[(x["dest"],x["src"]) for x in req["files"]]
    items.append((rpath,(json.dumps(receipt,indent=1)+"\n").encode()))
    result,_=br.commit_items(gh,"git","main","fixture/results",items,"synthetic candidate and receipt",remote=remote_url)
    p.need(result,"MISSING_RESULT_COMMIT")
    checked=br.verify_git(p.VAULT,"fixture/results",req["files"],remote=remote_url)
    p.need(len(checked)==len(req["files"]) and all(x["ok"] for x in checked),"BINREG_READBACK")
    p.git(reader,"fetch","-q",remote_url,result)
    final=native/"readback.blend"
    native_entry=next(x for x in req["files"] if x["dest"].endswith(".blend"))
    p.restore(reader,result,native_entry["dest"],native_entry["git_blob"],native_entry["sha256"],final)
    b("verify",final,final)
    p.need(json.loads(p.git(reader,"show",result+":"+rpath))==receipt,"RECEIPT_READBACK")
    print(json.dumps({"status":"SYNTHETIC_NATIVE_BINREG_ROUNDTRIP_PASS","source_sha256":sha,
        "candidate_sha256":native_entry["sha256"],"checked_files":len(checked),
        "receipt_readback":True,"source_unchanged":True,"local_fixture_remote_only":True}))

if __name__=="__main__":
    run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
